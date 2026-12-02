# Bus caching: design notes

Status: **proposal, not implemented.**

Register accesses over JTAG/UART are slow (each one is a full round trip).
A cache could avoid reads whose answer is already known, mostly the read
in a read-modify-write. These notes record the design discussed so far.

## 1. Where the cache lives

A `CachedBus(Bus)` that wraps another bus, the same way `SubBus` does.
Drivers don't change, because they still talk to a `Bus`.

Use one cache per driver, placed below its `SubBus`:

```python
window = SubBus(root, offset=0x4000_0000, size=0x1000)
gpio = AxiGpio(CachedBus(window, [r for r in AxiGpio.Registers if r.cacheable]))
```

The cache then sees module-relative addresses, which are the same numbers as
the values in the driver's `Registers` enum. A single cache over the root bus
would need a combined address map covering every module.

## 2. Which registers may be cached

The bus only sees addresses. Whether an address is safe to cache depends on
the register at that address, so the decision has to come from the driver's
register map.

A register is safe to cache only if **nothing but our own writes can change it**.

| Kind of register                                    | Cache? | Example                                   |
|-----------------------------------------------------|--------|-------------------------------------------|
| R/W control or config register without side effects | yes    | `gpio_tri`, `gier`, `ip_ier`, VGA timing  |
| Write-only                                          | yes: store what was written, so it can be read back | command/config registers you can't read |
| Status, counters, input data                        | no     | `ip_isr`, frequency counter `Status`      |
| Read or write has side effects                      | no     | FIFO ports, clear-on-read, W1C, toggle-on-write (`ip_isr` is R/TOW) |
| Mixed                                               | no, unless split | `gpio_data` (output bits read back what was written, input bits follow the pins) |

Rules:

- **Default to not caching.** Caching a register by mistake causes silent wrong
  values that are very hard to debug. Not caching one only costs a slow read.
- **Always write through.** Every write goes to the hardware immediately and
  also updates the cache. Never hold writes back to send later (write-back):
  that changes the hardware's timing and order.

## 3. Describing registers: `RegSpec`

Today the access types (`# R/W`, `# R/TOW`) are only comments. To let the
cache read them, they need to become data in the register map.

### Rejected: tuple values on `IntEnum`

```python
gpio_tri = 0x0004, True, Access.RW, 0xFFFFFFFF, 32   # which number is which?
```

This doesn't scale:

1. Enum members can't take keyword arguments, so every new property is
   another position in a tuple.
2. Two members with the same value become aliases. Two registers at one
   address (a FIFO's read and write ports, or different meanings on read and
   on write) silently merge, and the second takes the first one's properties.
3. Attributes added in `__new__` are invisible to type checkers unless they
   are also declared in the class body.
4. There's no room for bit fields.

### Proposed: the enum value is a dataclass

```python
class Access(Enum):
    RW = 'rw'; RO = 'ro'; WO = 'wo'; W1C = 'w1c'; TOW = 'tow'

@dataclass(frozen=True)
class RegSpec:
    address: int
    access: Access = Access.RW
    hw_writes: bool = False        # hardware can change the value (status, inputs, counters)
    reset: int = 0

class Reg(IntEnum):
    spec: RegSpec                  # declared here, so type checkers see it

    def __new__(cls, spec: RegSpec):
        obj = int.__new__(cls, spec.address)
        obj._value_ = spec.address
        obj.spec = spec
        return obj

    @property
    def cacheable(self) -> bool:
        return self.spec.access in (Access.RW, Access.WO) and not self.spec.hw_writes

class AxiGpio(Module):
    class Registers(Reg):
        gpio_data = RegSpec(0x0000, hw_writes=True)
        gpio_tri  = RegSpec(0x0004, reset=0xFFFFFFFF)
        ip_isr    = RegSpec(0x0120, access=Access.TOW, hw_writes=True)
```

- Members are still integers, so `bus.write_u32(self.Registers.gpio_tri, ...)`
  and `reg + stride` keep working.
- Properties are named, and adding one means adding one field to `RegSpec`.
- **Store what a register is** (software access, whether hardware writes it),
  **then work out policies** such as `cacheable`. A new policy is then a new
  property, and the register maps don't change. SystemRDL uses the same model
  (`sw=` and `hw=` on each register).
- Still open: registers sharing an address (enum aliasing). They would have to
  be listed separately.

## 4. `CachedBus` sketch

```python
class CachedBus(Bus):
    def __init__(self, bus: Bus, cacheable: Iterable[int]):
        self.bus = bus
        self._cacheable = frozenset(cacheable)
        self._cache: dict[int, bytes] = {}

    def read(self, address, length):
        if address in self._cacheable:
            hit = self._cache.get(address)
            if hit is not None and len(hit) == length:
                return hit
            data = self.bus.read(address, length)
            self._cache[address] = data
            return data
        return self.bus.read(address, length)

    def write(self, address, data):
        self.bus.write(address, data)          # write-through: hardware first
        if address in self._cacheable:
            self._cache[address] = bytes(data)

    def invalidate(self) -> None:
        self._cache.clear()
```

## 5. Open questions

- **Invalidation:** after the FPGA is reprogrammed or reset, or after a
  driver's `reset()`, the cache holds values that are no longer true.
  At minimum provide `invalidate()`; a driver's `reset()` should probably call it.
- **How the cache is keyed:** by start address only is simplest and enough
  for 32-bit accesses. Caching byte by byte (like `StubBus.memory_map`) would
  also handle partial and overlapping accesses, at the cost of more complexity.
- **Whether it's worth it:** if read-modify-write only happens in a few places,
  having the driver remember the last value it wrote (for example `AxiGpio`
  storing its tristate setting) is simpler and more explicit. `CachedBus` pays
  off once several drivers need it.

## 6. Longer term: generated register maps

Once register maps need bit fields, reset values, and access types across
many IPs, writing them by hand in Python stops scaling. The next step is one
machine-readable register description that generates everything else:

- **SystemRDL + PeakRDL:** from one `.rdl` file, generates the HDL register
  bank, a Python register access layer (`peakrdl-python`) and HTML documentation.
- **Your own YAML/JSON plus a small generator,** for example driven by
  `axi4lite__regbank`, so the HDL and the Python driver can't disagree.

Third-party IP (AXI GPIO, PG144) has no such file, so it would get a
hand-written `.rdl`, written once.

| How far we go                                   | Approach                                    |
|-------------------------------------------------|---------------------------------------------|
| Caching plus a few flags per register           | `IntEnum` with `RegSpec` values (section 3) |
| Bit fields, reset values, generated docs, HDL kept in sync | SystemRDL/PeakRDL or own generator |
