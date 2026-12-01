from __future__ import annotations

from abc import ABC, abstractmethod

from .utils import bytes2int, int2bytes


################################################################################
class AddressOutOfRangeError(Exception):
    def __init__(self, address: int, length: int, size: int):
        super().__init__(f'Access 0x{address:X}+{length} outside window of size 0x{size:X}')


################################################################################
class Bus(ABC):
    @abstractmethod
    def read(self, address: int, length: int) -> bytes: ...

    @abstractmethod
    def write(self, address: int, data: bytes) -> None: ...

    def read_u32(self, address: int) -> int:
        return bytes2int(self.read(address, 4))

    def write_u32(self, address: int, value: int) -> None:
        self.write(address, int2bytes(value, 4))


################################################################################
class SubBus(Bus):
    def __init__(self, bus: Bus, offset: int, size: int):
        self.bus = bus
        self.offset = offset
        self.size = size

    def read(self, address: int, length: int) -> bytes:
        self._check_range(address, length)
        return self.bus.read(self._get_downstream_address(address), length)

    def write(self, address: int, data: bytes) -> None:
        self._check_range(address, len(data))
        self.bus.write(self._get_downstream_address(address), data)

    def _check_range(self, address: int, length: int) -> None:
        if not (0 <= address and address + length <= self.size):
            raise AddressOutOfRangeError(address, length, self.size)

    def _get_downstream_address(self, address: int) -> int:
        return address + self.offset


################################################################################
class StubBus(Bus):
    def __init__(self):
        self.memory_map: dict[int, int] = {}

    def read(self, address: int, length: int) -> bytes:
        return bytes(self.memory_map.get(addr, 0) for addr in range(address, address + length))

    def write(self, address: int, data: bytes) -> None:
        for idx, el in enumerate(data):
            self.memory_map[address + idx] = el
