from __future__ import annotations

import pytest
from fpga_modules import jtag2axi
from fpga_modules.jtag2axi import Jtag2Axi


################################################################################
class FakeXsct:
    """Records Tcl commands and answers `mrd` with a canned response."""

    def __init__(self, answer: str = ''):
        self.commands: list[str] = []
        self.answer = answer

    def do(self, command: str) -> str:
        self.commands.append(command)
        return self.answer if command.startswith('mrd') else ''


@pytest.fixture
def xsct():
    return FakeXsct()


@pytest.fixture
def bus(xsct):
    bus = Jtag2Axi(xsct)
    xsct.commands.clear()       # drop connect/targets issued by __init__
    return bus


################################################################################
class TestJtag2AxiWrite:
    def test_single_word(self, bus, xsct):
        bus.write(0x10, b'\x78\x56\x34\x12')
        assert xsct.commands == [f'mwr -size w 16 {{ {0x12345678} }}']


    def test_multiple_words_are_little_endian(self, bus, xsct):
        bus.write(0x0, b'\x01\x00\x00\x00\xFF\xFF\xFF\xFF')
        assert xsct.commands == [f'mwr -size w 0 {{ 1 {0xFFFFFFFF} }}']


    def test_accepts_bytearray(self, bus, xsct):
        bus.write(0x0, bytearray(b'\x02\x00\x00\x00'))
        assert xsct.commands == ['mwr -size w 0 { 2 }']


    @pytest.mark.parametrize('data', [b'', b'\x01', b'\x01\x02\x03', b'\x01\x02\x03\x04\x05\x06'])
    def test_rejects_length_not_multiple_of_4(self, bus, xsct, data):
        with pytest.raises(ValueError, match='multiple of 4'):
            bus.write(0x0, data)
        assert xsct.commands == []


    def test_rejects_unaligned_address(self, bus, xsct):
        with pytest.raises(ValueError, match='address'):
            bus.write(0x2, b'\x00\x00\x00\x00')
        assert xsct.commands == []


################################################################################
class TestJtag2AxiRead:
    def test_single_word(self, bus, xsct):
        xsct.answer = str(0x12345678)

        assert bus.read(0x10, 4) == b'\x78\x56\x34\x12'
        assert xsct.commands == ['mrd -size w -value 16 1']


    def test_multiple_words(self, bus, xsct):
        xsct.answer = f'1 {0xFFFFFFFF}'

        assert bus.read(0x0, 8) == b'\x01\x00\x00\x00\xFF\xFF\xFF\xFF'
        assert xsct.commands == ['mrd -size w -value 0 2']


    def test_returns_bytes(self, bus, xsct):
        xsct.answer = '0'
        assert type(bus.read(0x0, 4)) is bytes


    @pytest.mark.parametrize('answer', ['1  2', ' 1 2 ', '1\n2', '1\t2\n'])
    def test_tolerates_whitespace_in_answer(self, bus, xsct, answer):
        xsct.answer = answer
        assert bus.read(0x0, 8) == b'\x01\x00\x00\x00\x02\x00\x00\x00'


    @pytest.mark.parametrize('length', [0, 1, 3, 6])
    def test_rejects_length_not_multiple_of_4(self, bus, xsct, length):
        with pytest.raises(ValueError, match='multiple of 4'):
            bus.read(0x0, length)
        assert xsct.commands == []


    def test_rejects_unaligned_address(self, bus, xsct):
        with pytest.raises(ValueError, match='address'):
            bus.read(0x2, 4)
        assert xsct.commands == []


    def test_u32_helpers_roundtrip_through_read(self, bus, xsct):
        xsct.answer = str(0xCAFEBABE)
        assert bus.read_u32(0x8) == 0xCAFEBABE


################################################################################
class TestJtag2AxiOpen:
    @pytest.fixture
    def server_log(self, monkeypatch):
        """Pretend no server is running, so open() starts one; log its lifecycle."""
        log = []

        class FakeServer:
            def __init__(self, path, port):
                log.append('start')

            def stop(self):
                log.append('stop')

        def no_server(*args, **kwargs):
            raise ConnectionRefusedError

        monkeypatch.setattr(jtag2axi, 'Xsct', no_server)
        monkeypatch.setattr(jtag2axi, 'XsctServer', FakeServer)
        monkeypatch.setattr(jtag2axi, 'find_xsct', lambda path: 'xsct')
        return log


    def test_server_stopped_when_connect_times_out(self, monkeypatch, server_log):
        def timeout(port, timeout):
            raise TimeoutError

        monkeypatch.setattr(jtag2axi, '_connect', timeout)

        with pytest.raises(TimeoutError):
            with Jtag2Axi.open():
                pass
        assert server_log == ['start', 'stop']


    def test_started_server_stopped_on_exit(self, monkeypatch, server_log):
        xsct = FakeXsct()
        xsct.disconnect = lambda: server_log.append('disconnect')
        monkeypatch.setattr(jtag2axi, '_connect', lambda port, timeout: xsct)

        with Jtag2Axi.open() as bus:
            assert bus.xsct is xsct
        assert server_log == ['start', 'disconnect', 'stop']
