from __future__ import annotations

import pytest
from fpga_modules.bus import AddressOutOfRangeError, Bus, StubBus, SubBus


################################################################################
class RecordingBus(StubBus):
    """StubBus that also records every transaction it receives."""


    def __init__(self):
        super().__init__()
        self.reads: list[tuple[int, int]] = []
        self.writes: list[tuple[int, bytes]] = []


    def read(self, address: int, length: int) -> bytes:
        self.reads.append((address, length))
        return super().read(address, length)


    def write(self, address: int, data: bytes) -> None:
        self.writes.append((address, bytes(data)))
        super().write(address, data)


@pytest.fixture
def parent_bus():
    return RecordingBus()


@pytest.fixture
def sub_bus(parent_bus):
    return SubBus(parent_bus, offset=0x1000, size=0x100)


################################################################################
class TestAddressOutOfRangeError:
    def test_message_contains_access_details(self):
        exc = AddressOutOfRangeError(0xFD, 4, 0x100)
        assert str(exc) == 'Access 0xFD+4 outside window of size 0x100'


################################################################################
class TestBus:
    def test_cannot_instantiate_base(self):
        with pytest.raises(TypeError, match='abstract'):
            Bus()


    @pytest.mark.parametrize('missing', ['read', 'write'])
    def test_subclass_missing_method_cannot_be_instantiated(self, missing):
        methods = {
            'read': lambda self, address, length: bytes(length),
            'write': lambda self, address, data: None,
        }
        del methods[missing]
        Incomplete = type('Incomplete', (Bus,), methods)

        with pytest.raises(TypeError, match=missing):
            Incomplete()


    def test_read_u32_is_little_endian(self, stub_bus):
        stub_bus.write(0x10, bytes([0x78, 0x56, 0x34, 0x12]))
        assert stub_bus.read_u32(0x10) == 0x12345678


    def test_write_u32_is_little_endian(self, stub_bus):
        stub_bus.write_u32(0x20, 0xDEADBEEF)
        assert stub_bus.read(0x20, 4) == bytes([0xEF, 0xBE, 0xAD, 0xDE])


    @pytest.mark.parametrize('value', [0, 1, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF])
    def test_u32_roundtrip(self, stub_bus, value):
        stub_bus.write_u32(0x0, value)
        assert stub_bus.read_u32(0x0) == value


    def test_write_u32_rejects_values_wider_than_32_bits(self, stub_bus):
        with pytest.raises(OverflowError):
            stub_bus.write_u32(0x0, 1 << 32)


################################################################################
class TestStubBus:
    def test_unwritten_memory_reads_zero(self, stub_bus):
        assert stub_bus.read(0x1234, 8) == bytes(8)


    def test_read_zero_length(self, stub_bus):
        assert stub_bus.read(0x0, 0) == b''


    def test_write_then_read(self, stub_bus):
        stub_bus.write(0x40, b'\x01\x02\x03')
        assert stub_bus.read(0x40, 3) == b'\x01\x02\x03'


    def test_read_returns_bytes(self, stub_bus):
        stub_bus.write(0x0, bytearray(b'\xAA'))
        assert type(stub_bus.read(0x0, 1)) is bytes


    def test_write_populates_memory_map(self, stub_bus):
        stub_bus.write(0x8, b'\x11\x22')
        assert stub_bus.memory_map == {0x8: 0x11, 0x9: 0x22}


    def test_partial_overlap_read(self, stub_bus):
        stub_bus.write(0x2, b'\xAB\xCD')
        assert stub_bus.read(0x0, 6) == b'\x00\x00\xAB\xCD\x00\x00'


    def test_overwrite(self, stub_bus):
        stub_bus.write(0x0, b'\x01\x02\x03\x04')
        stub_bus.write(0x1, b'\xFF\xEE')
        assert stub_bus.read(0x0, 4) == b'\x01\xFF\xEE\x04'


    def test_instances_are_independent(self):
        a, b = StubBus(), StubBus()
        a.write(0x0, b'\x55')
        assert b.read(0x0, 1) == b'\x00'


################################################################################
class TestSubBus:
    def test_stores_attributes(self, parent_bus, sub_bus):
        assert sub_bus.bus is parent_bus
        assert sub_bus.offset == 0x1000
        assert sub_bus.size == 0x100


    def test_get_downstream_address(self, sub_bus):
        assert sub_bus._get_downstream_address(0x0) == 0x1000
        assert sub_bus._get_downstream_address(0x24) == 0x1024


    def test_read_forwards_with_offset(self, parent_bus, sub_bus):
        parent_bus.write(0x1010, b'\xCA\xFE')
        parent_bus.reads.clear()

        assert sub_bus.read(0x10, 2) == b'\xCA\xFE'
        assert parent_bus.reads == [(0x1010, 2)]


    def test_write_forwards_with_offset(self, parent_bus, sub_bus):
        sub_bus.write(0x20, b'\x01\x02\x03\x04')

        assert parent_bus.writes == [(0x1020, b'\x01\x02\x03\x04')]
        assert parent_bus.read(0x1020, 4) == b'\x01\x02\x03\x04'


    def test_u32_roundtrip(self, parent_bus, sub_bus):
        sub_bus.write_u32(0x4, 0x12345678)
        assert sub_bus.read_u32(0x4) == 0x12345678
        assert parent_bus.read_u32(0x1004) == 0x12345678


    def test_can_be_nested(self, parent_bus):
        outer = SubBus(parent_bus, offset=0x1000, size=0x1000)
        inner = SubBus(outer, offset=0x100, size=0x100)

        inner.write_u32(0x8, 0xA5A5A5A5)
        assert parent_bus.writes == [(0x1108, bytes([0xA5] * 4))]


    @pytest.mark.parametrize('address, length', [
        (0x0, 1),      # first byte
        (0x0, 0x100),  # whole window
        (0xFC, 4),     # last word
        (0xFF, 1),     # last byte
    ])
    def test_in_range_accepted(self, sub_bus, address, length):
        sub_bus.write(address, bytes(length))
        assert sub_bus.read(address, length) == bytes(length)


    @pytest.mark.parametrize('address, length', [
        (-1, 1),       # negative address
        (-4, 4),       # negative address, ends inside window
        (0x100, 1),    # just past the end
        (0xFD, 4),     # word straddling the end
        (0x0, 0x101),  # longer than the window
        (0x1000, 4),   # far out of range
    ])
    def test_out_of_range_rejected(self, parent_bus, sub_bus, address, length):
        with pytest.raises(AddressOutOfRangeError):
            sub_bus.read(address, length)
        with pytest.raises(AddressOutOfRangeError):
            sub_bus.write(address, bytes(length))

        assert parent_bus.reads == []
        assert parent_bus.writes == []
