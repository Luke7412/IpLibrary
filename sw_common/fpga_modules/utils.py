from __future__ import annotations


################################################################################
def int2bytes(x: int, length) -> bytes:
    return x.to_bytes(length, "little")


def bytes2int(x: bytes) -> int:
    return int.from_bytes(x, "little")