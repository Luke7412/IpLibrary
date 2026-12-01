from __future__ import annotations

import re
from dataclasses import FrozenInstanceError, fields
from pathlib import Path
from typing import get_args

import pytest
from fpga_modules import VGA, VGA_Config
from fpga_modules.vga.vga import VGA_CONFIGS, VGA_ConfigName

R = VGA.Registers
SRC = Path(__file__).parents[2] / 'src'

TIMING_FIELDS = [f.name for f in fields(VGA_Config) if f.name not in ('index', 'pix_clk')]


@pytest.fixture
def vga(stub_bus):
    return VGA(stub_bus)


@pytest.fixture
def recorded_writes(stub_bus, monkeypatch):
    writes = []
    monkeypatch.setattr(stub_bus, 'write_u32', lambda addr, val: writes.append((addr, val)))
    return writes


################################################################################
# HDL parsing helpers
################################################################################
def hdl_presets() -> dict[str, dict]:
    """Parse vga_configs from vga_pkg.sv into {name: {field: value}}."""
    text = (SRC / 'vga_pkg.sv').read_text()
    presets = {}
    for index, body in re.findall(r'(\d+):\s*\'\{(.*?)\}', text, re.DOTALL):
        entries = dict(re.findall(r'(\w+):\s*([^,\s]+)', body))
        name = entries.pop('name').strip('"')
        presets[name] = {'index': int(index), **{k.lower(): float(v) if '.' in v else int(v)
                                                for k, v in entries.items()}}
    return presets


def hdl_register_map() -> dict[str, int]:
    """Parse the read decoder of vga_reg_intf.sv into {register: address}."""
    text = (SRC / 'vga_reg_intf.sv').read_text()
    return {name: int(addr, 16)
            for addr, name in re.findall(r"'h([0-9A-Fa-f]+)\s*:\s*ctrl_rdata\s*<=\s*(\w+);", text)}


################################################################################
class TestVgaConfigs:
    def test_indices_are_unique_and_contiguous(self):
        assert sorted(c.index for c in VGA_CONFIGS.values()) == list(range(len(VGA_CONFIGS)))


    def test_config_is_immutable(self):
        with pytest.raises(FrozenInstanceError):
            VGA_CONFIGS['640x480p60'].h_res = 1  # pyright: ignore[reportAttributeAccessIssue]  (runtime check)


    @pytest.mark.parametrize('name', VGA_CONFIGS)
    def test_values_fit_16_bit_registers(self, name):
        config = VGA_CONFIGS[name]
        for field in TIMING_FIELDS:
            assert 0 < getattr(config, field) <= 0xFFFF, field


    @pytest.mark.parametrize('name', VGA_CONFIGS)
    def test_name_matches_resolution(self, name):
        config = VGA_CONFIGS[name]
        assert name.startswith(f'{config.h_res}x{config.v_res}p')


    def test_config_name_literal_matches_presets(self):
        assert list(get_args(VGA_ConfigName)) == list(VGA_CONFIGS)


    def test_same_presets_as_hdl(self):
        assert set(VGA_CONFIGS) == set(hdl_presets())


    @pytest.mark.parametrize('name', VGA_CONFIGS)
    def test_preset_matches_hdl(self, name):
        hdl = hdl_presets()[name]
        config = VGA_CONFIGS[name]

        assert config.index == hdl['index']
        for field in TIMING_FIELDS:
            assert getattr(config, field) == hdl[field], field
        assert config.pix_clk == pytest.approx(hdl['pix_clk'] * 1e6)   # HDL in MHz, Python in Hz


################################################################################
class TestVgaRegisters:
    @pytest.mark.parametrize('field', TIMING_FIELDS)
    def test_timing_register_matches_hdl(self, field):
        assert R[field] == hdl_register_map()[field]


    def test_module_id_address_matches_hdl(self):
        text = (SRC / 'vga_reg_intf.sv').read_text()
        assert re.search(rf"'h{R.ModuleId:03X}\s*:\s*ctrl_rdata\s*<=\s*'hDEADBEEF", text)


################################################################################
class TestVga:
    def test_get_module_id(self, vga, stub_bus):
        stub_bus.write_u32(R.ModuleId, 0xDEADBEEF)
        assert vga.get_module_id() == 0xDEADBEEF


    @pytest.mark.parametrize('name', VGA_CONFIGS)
    def test_set_config_writes_all_timing_registers(self, vga, stub_bus, name):
        vga.set_config(name)

        config = VGA_CONFIGS[name]
        for field in TIMING_FIELDS:
            assert stub_bus.read_u32(R[field]) == getattr(config, field), field


    def test_set_config_writes_each_register_once(self, vga, recorded_writes):
        vga.set_config('800x600p60')
        assert sorted(addr for addr, _ in recorded_writes) == sorted(R[f] for f in TIMING_FIELDS)


    def test_set_config_unknown_name(self, vga, stub_bus):
        with pytest.raises(KeyError):
            vga.set_config('1920x1080p60')  # pyright: ignore[reportArgumentType]  (runtime check)
        assert stub_bus.memory_map == {}


################################################################################
@pytest.mark.hardware
def test_vga_readback(hw_bus):
    ...
