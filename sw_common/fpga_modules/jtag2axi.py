################################################################################
# Driver for: JTAG to AXI Master v1.2 Product Guide (PG174)
# ref: 
#   - https://docs.amd.com/v/u/en-US/jtag_axi
#   - https://docs.amd.com/r/en-US/ug908-vivado-programming-debugging/Closing-the-Hardware-Target
################################################################################


from __future__ import annotations

import os
import shutil
import time
from contextlib import contextmanager
from pathlib import Path

from pysct.core import PORT, Xsct, XsctServer

from .bus import Bus
from .utils import bytes2int, int2bytes


################################################################################
def find_xsct(path: str | os.PathLike | None = None) -> Path:
    """Explicit argument > XSCT env var > xsct/xsdb on PATH."""
    candidate = (
        path 
        or os.environ.get("XSCT") 
        or shutil.which("xsct") 
        or shutil.which("xsdb")
    )
    if not candidate:
        raise FileNotFoundError("xsct not found: pass xsct_path, set XSCT, or add Vitis/bin to PATH")
    return Path(candidate)


def _connect(port: int, timeout: float) -> Xsct:
    deadline = time.monotonic() + timeout
    while True:
        try:
            return Xsct(port=port)
        except OSError:                      # server not listening (yet)
            if time.monotonic() > deadline:
                raise
            time.sleep(0.5)



################################################################################
def _check_aligned(address: int) -> None:
    if address % 4 != 0:
        raise ValueError(f'address 0x{address:X} must be a multiple of 4')


def _check_length(length: int) -> None:
    if length <= 0 or length % 4 != 0:
        raise ValueError(f'length must be a positive multiple of 4, got {length}')


class Jtag2Axi(Bus):
    def __init__(self, xsct: Xsct, target: str = "*JTAG2AXI*"):
        self.xsct = xsct
        self.xsct.do("connect")              # starts/attaches the local hw_server
        self.xsct.do(f'targets -set -nocase -filter {{name =~ "{target}"}}')

    @classmethod
    @contextmanager
    def open(cls, xsct_path:Path|None=None, port: int=PORT, startup_timeout: float=60, **kw):
        server = None
        try:
            xsct = Xsct(port=port)           # reuse a server that's already running
        except OSError:
            server = XsctServer(find_xsct(xsct_path), port)
            try:
                xsct = _connect(port, startup_timeout)
            except BaseException:            # don't leave the started server running
                server.stop()
                raise
        try:
            yield cls(xsct, **kw)
        finally:
            try:
                xsct.disconnect()
            finally:
                if server is not None:
                    server.stop()

    def write(self, address: int, data: bytes) -> None:
        _check_aligned(address)
        _check_length(len(data))

        words = [bytes2int(data[i:i+4]) for i in range(0, len(data), 4)]
        words_str = ' '.join(map(str, words))
        self.xsct.do(f'mwr -size w {address} {{ {words_str} }}')

    def read(self, address: int, length: int) -> bytes:
        _check_aligned(address)
        _check_length(length)

        answer: str = self.xsct.do(f'mrd -size w -value {address} {length // 4}')
        
        words = answer.split()
        if len(words) != length // 4:
            raise RuntimeError(f'mrd returned {len(words)} words, expected {length // 4}: {answer!r}')
        
        return b''.join(int2bytes(int(word), 4) for word in words)
