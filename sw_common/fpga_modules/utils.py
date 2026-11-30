from __future__ import annotations


################################################################################
def int2bytes(x: int, length) -> list[int]:
    return [x >> 8 * i & 0xFF for i in range(length)]


def bytes2int(x: list[int]) -> int:
    return sum([x[i] << 8 * i for i in range(len(x))])
