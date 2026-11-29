from enum import IntEnum

from .axi import Bus
from .module import Module


################################################################################
class BRAM(Module):
    class Registers(IntEnum):
        ...

    def __init__(self, bus: Bus):
        super().__init__(bus)

    def read(self, address: int, length: int) -> list[int]:
        return self.bus.read(address, length)

    def write(self, address: int, data: list[int]) -> None:
        self.bus.write(address, data)
