from __future__ import annotations

import os
import shutil
import time
from contextlib import contextmanager
from pathlib import Path

from pysct.core import PORT, Xsct, XsctServer

from .bus import Bus
from .utils import bytes2int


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
def check_address(address):
    if address % 4 != 0:
        raise ValueError('address must be multiple of 4')


class Jtag2Axi(Bus):
    def __init__(self, xsct: Xsct, target: str = "*JTAG2AXI*"):
        self.xsct = xsct
        self.xsct.do("connect")              # starts/attaches the local hw_server
        self.xsct.do(f'targets -set -nocase -filter {{name =~ "{target}"}}')

    @classmethod
    @contextmanager
    def open(cls, xsct_path=None, port: int=PORT, startup_timeout: float=60, **kw):
        server = None
        try:
            xsct = Xsct(port=port)           # reuse a server that's already running
        except OSError:
            server = XsctServer(find_xsct(xsct_path), port)
            xsct = _connect(port, startup_timeout)
        try:
            yield cls(xsct, **kw)
        finally:
            xsct.disconnect()
            if server is not None:
                server.stop()

    def write(self, address: int, data: list[int]) -> None:
        check_address(address)
        data = [bytes2int(data[i:i+4]) for i in range(0, len(data), 4)]
        data_str = ' '.join(map(str, data))
        self.xsct.do(f'mwr -size w {address} {{ {data_str} }}')

    def read(self, address: int, length: int) -> list[int]:
        check_address(address)
        data : str = self.xsct.do(f'mrd -size b -value {address} {length}')
        return [int(x) for x in data.split(' ')]

    def read_i32(self, address: int) -> int:
        check_address(address)
        return int(self.xsct.do(f'mrd -size w -value {address}'))

    def write_i32(self, address: int, data: int) -> None:
        check_address(address)
        self.xsct.do(f'mwr -size w {address} {data}')
