from __future__ import annotations

import pytest
from fpga_modules import Identifier

R = Identifier.Registers


################################################################################
def load_identifier(bus, name: str = 'TEST', major: int = 1, minor: int = 0, module_id: int = 0) -> None:
    """Fill `bus` with the register contents identifier.sv produces.

    NAME is a 16-byte SystemVerilog string: right-aligned, zero-padded on the
    left, split into 4 words (NAME_ARR[0] = most significant) at 0x04..0x10.
    """
    packed = name.encode('ascii').rjust(16, b'\x00')
    for i in range(4):
        bus.write_u32(R.Name + 4*i, int.from_bytes(packed[4*i:4*i+4], 'big'))
    bus.write_u32(R.Version, (major << 16) | minor)
    bus.write_u32(R.ModuleId, module_id)


@pytest.fixture
def identifier(stub_bus):
    return Identifier(stub_bus)


################################################################################
class TestIdentifierName:
    @pytest.mark.parametrize('name', [
        'TEST',                 # default NAME generic
        'A',                    # single character
        'ABCDEFGHIJKLMNOP',     # maximum length, fills all 4 words
        'build_2026_12',        # spans a word boundary, not word aligned
        'v1.0-rc1',
    ])
    def test_decodes_hardware_layout(self, identifier, stub_bus, name):
        load_identifier(stub_bus, name=name)
        assert identifier.get_name() == name


    def test_empty_name(self, identifier, stub_bus):
        load_identifier(stub_bus, name='')
        assert identifier.get_name() == ''


    def test_unprogrammed_registers_give_empty_name(self, identifier):
        assert identifier.get_name() == ''


    def test_strips_surrounding_spaces(self, identifier, stub_bus):
        load_identifier(stub_bus, name='  MY BUILD  ')
        assert identifier.get_name() == 'MY BUILD'


    def test_keeps_inner_spaces(self, identifier, stub_bus):
        load_identifier(stub_bus, name='MY  BUILD')
        assert identifier.get_name() == 'MY  BUILD'


    def test_reads_all_four_name_registers(self, identifier, stub_bus, monkeypatch):
        calls = []
        original = stub_bus.read
        monkeypatch.setattr(stub_bus, 'read', lambda a, n: calls.append((a, n)) or original(a, n))

        identifier.get_name()
        assert calls == [(R.Name, 16)]


################################################################################
class TestIdentifierVersion:
    @pytest.mark.parametrize('major, minor', [
        (1, 0),                 # default generics
        (0, 0),
        (2, 15),
        (0x1234, 0x5678),
        (0xFFFF, 0xFFFF),       # both fields at their 16-bit maximum
    ])
    def test_decodes_major_minor(self, identifier, stub_bus, major, minor):
        load_identifier(stub_bus, major=major, minor=minor)
        assert identifier.get_version() == (major, minor)


    def test_fields_do_not_leak(self, identifier, stub_bus):
        load_identifier(stub_bus, major=0, minor=0xFFFF)
        assert identifier.get_version() == (0, 0xFFFF)

        load_identifier(stub_bus, major=0xFFFF, minor=0)
        assert identifier.get_version() == (0xFFFF, 0)


################################################################################
class TestIdentifierModuleId:
    def test_reads_module_id_register(self, identifier, stub_bus):
        load_identifier(stub_bus, module_id=0xC0FFEE01)
        assert identifier.get_module_id() == 0xC0FFEE01


################################################################################
class TestIdentifierPrint:
    def test_prints_all_fields(self, identifier, stub_bus, capsys):
        load_identifier(stub_bus, name='MYBUILD', major=3, minor=7, module_id=0xAB)

        identifier.print()

        assert capsys.readouterr().out == '\n\tID: 0xab\n\tName: MYBUILD\n\tVersion: v3.7\n'


################################################################################
@pytest.mark.hardware
def test_identifier_readback(hw_bus):
    ...
