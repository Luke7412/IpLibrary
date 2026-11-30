from __future__ import annotations

from abc import ABC

from .utils import bytes2int, int2bytes


################################################################################
class AddressOutOfRangeException(Exception):
    def __init__(self):
        self.message = 'Address out of range.'
        super().__init__(self.message)


################################################################################
class Bus(ABC):
    def read(self, address: int, length: int) -> bytes:
        raise NotImplementedError(f'Function "read" not implemented in class "{self.__class__.__name__}"')

    def write(self, address: int, data: bytes) -> None:
        raise NotImplementedError(f'Function "write" not implemented in class "{self.__class__.__name__}"')

    def read_i32(self, address: int) -> int:
        return bytes2int(self.read(address, 4))

    def write_i32(self, address: int, value: int) -> None:
        self.write(address, int2bytes(value, 4))


################################################################################
class BasicBus(Bus):
    def __init__(self, bus: Bus, offset: int, range: int):
        self.bus = bus
        self.offset = offset
        self.range = range

    def read(self, address: int, length: int) -> bytes:
        self.check_transaction(address, length)
        data = self.bus.read(self.update_address(address), length)
        return data

    def write(self, address: int, data: bytes) -> None:
        self.check_transaction(address, len(data))
        self.bus.write(self.update_address(address), data)

    def check_transaction(self, address: int, length: int) -> None:
        if not 0 <= address and address + length < self.range:
            raise AddressOutOfRangeException()

    def update_address(self, address: int) -> int:
        return address + self.offset


################################################################################
class StubBus(Bus):
    def __init__(self):
        self.memory_map: dict[int, int] = {}

    def read(self, address: int, length: int) -> bytes:
        data_bytes = bytearray()

        for addr in range(address, address+length):
            data_bytes.append(self.memory_map.get(addr, 0))
                
        return bytes(data_bytes)

    def write(self, address: int, data: bytes) -> None:
        for idx, el in enumerate(data):
            self.memory_map[address + idx] = el
