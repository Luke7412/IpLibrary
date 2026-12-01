################################################################################
# Driver for: AXI GPIO LogiCORE IP Product Guide (PG144)
# ref: 
#   - https://docs.amd.com/r/en-US/axi_gpio/Introduction
################################################################################


from dataclasses import dataclass
from enum import IntEnum

from .bus import Bus
from .module import Module


################################################################################
@dataclass(frozen=True)
class AxiGpioConfig:
    """Build-time parameters of the AXI GPIO IP instance (PG144, IP defaults)."""
    is_dual: bool = False
    interrupt_present: bool = False
    gpio_width: int = 32
    gpio2_width: int = 32
    dout_default: int = 0x00000000
    tri_default: int = 0xFFFFFFFF
    dout_default2: int = 0x00000000
    tri_default2: int = 0xFFFFFFFF


################################################################################
class AxiGpio(Module):
    class Registers(IntEnum):
        gpio_data =  0x0000     # R/W   | Channel 1 AXI GPIO Data Register
        gpio_tri =   0x0004     # R/W   | Channel 1 AXI GPIO 3-state Control Register
        gpio2_data = 0x0008     # R/W   | Channel 2 AXI GPIO Data Register             (C_IS_DUAL)
        gpio2_tri =  0x000C     # R/W   | Channel 2 AXI GPIO 3-state Control Register  (C_IS_DUAL)
        gier =       0x011C     # R/W   | Global Interrupt Enable Register             (C_INTERRUPT_PRESENT)
        ip_ier =     0x0128     # R/W   | IP Interrupt Enable Register                 (C_INTERRUPT_PRESENT)
        ip_isr =     0x0120     # R/TOW | IP Interrupt Status Register                 (C_INTERRUPT_PRESENT)

    CHANNEL_STRIDE = 0x8        # channel 2 registers = channel 1 registers + stride

    def __init__(self, bus: Bus, config: AxiGpioConfig = AxiGpioConfig()):
        super().__init__(bus)
        self.config = config

    def reset(self, channel: int) -> None:
        """Restore the channel to its hardware reset values (C_TRI_DEFAULT, C_DOUT_DEFAULT)."""
        if channel == 2:
            tri, dout = self.config.tri_default2, self.config.dout_default2
        else:
            tri, dout = self.config.tri_default, self.config.dout_default
        self.set_tristate(channel, tri)
        self.write(channel, dout)

    def set_tristate(self, channel: int, value: int) -> None:
        self.bus.write_u32(self._reg(channel, self.Registers.gpio_tri), value)

    def read_tristate(self, channel: int) -> int:
        return self.bus.read_u32(self._reg(channel, self.Registers.gpio_tri))

    def write(self, channel: int, value: int) -> None:
        self.bus.write_u32(self._reg(channel, self.Registers.gpio_data), value)

    def read(self, channel: int) -> int:
        return self.bus.read_u32(self._reg(channel, self.Registers.gpio_data))

    def _reg(self, channel: int, reg: Registers) -> int:
        """Address of channel-1 register `reg` for the given channel (1 or 2)."""
        if channel not in (1, 2):
            raise ValueError(f'Invalid channel {channel}, expected 1 or 2.')
        if channel == 2 and not self.config.is_dual:
            raise ValueError('Channel 2 not available: IP built without dual channel (C_IS_DUAL = 0).')
        return reg + self.CHANNEL_STRIDE * (channel - 1)
