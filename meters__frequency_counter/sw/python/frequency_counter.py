from enum import IntEnum
from time import sleep

from fpga_modules.bus import Bus
from fpga_modules.module import Module


################################################################################
class FrequencyCounter(Module):
    """Driver for the frequency_counter IP.

    The IP counts ``sen_clk`` cycles during a gate time of ``1 us * 2**(4*div)``
    with a 16-bit counter. ``div`` sets the trade-off between range and
    resolution:

    ===  =========  =========  ==========
    div  Gate time  Max freq   Resolution
    ===  =========  =========  ==========
    0    1 us       65.5 GHz   1 MHz
    1    16 us      4.1 GHz    62.5 kHz
    2    256 us     256 MHz    3.9 kHz
    3    4.1 ms     16 MHz     244 Hz
    4    65.5 ms    1 MHz      15 Hz
    5    1.05 s     62.5 kHz   ~1 Hz
    ===  =========  =========  ==========

    The max freq above is the counter limit only; the real limit is set by how
    fast ``sen_clk`` the fabric can take. A count above 0xFFFF sets the
    overflow flag.
    """

    class Registers(IntEnum):
        ModuleId = 0x00
        DivSel = 0x04
        Status = 0x08

    def __init__(self, bus: Bus):
        super().__init__(bus)
        self.div = None

    def get_module_id(self) -> int:
        return self.bus.read_u32(self.Registers.ModuleId)

    def set_div(self, div:int) -> None:
        if not (0 <= div <= 5):
            raise ValueError("div must be in [0:5]")
        self.bus.write_u32(self.Registers.DivSel, div)
        self.div = div
        # Dummy read of frequency to clean "updated" register
        self.get_next_value()

    def get_div(self) -> int:
        self.div = self.bus.read_u32(self.Registers.DivSel)
        return self.div

    def get_frequency(self) -> float | None:
        if self.div is None:
            self.get_div()

        for i in range(2):
            sleep(1e-6 * 2**(4*self.div))
            freq_cnt, overflow, updated = self.get_next_value()
            if updated:
                break

        freq = freq_cnt / (0.000001 * 2**(4*self.div))
        return (None if overflow else freq, updated)

    def get_next_value(self) -> tuple[int, bool, bool]:
        value = self.bus.read_u32(self.Registers.Status)
        freq_cnt = value & 0xFFFF
        overflow = value >> 16 & 0x1
        updated = value >> 17 & 0x1
        return freq_cnt, bool(overflow), bool(updated)
