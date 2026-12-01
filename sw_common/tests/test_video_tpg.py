from __future__ import annotations

import pytest
from fpga_modules import (
    BackgroundPattern,
    ColorFormat,
    ColorMask,
    Overlay,
    VideoTPG,
    VideoTpgConfig,
)
from fpga_modules.video_tpg import _PATTERN_FEATURE

R = VideoTPG.Registers


@pytest.fixture
def tpg(stub_bus):
    return VideoTPG(stub_bus)


@pytest.fixture
def recorded_writes(stub_bus, monkeypatch):
    writes = []
    monkeypatch.setattr(stub_bus, 'write_u32', lambda addr, val: writes.append((addr, val)))
    return writes


def tpg_without(stub_bus, **disabled):
    return VideoTPG(stub_bus, VideoTpgConfig(**dict.fromkeys(disabled, False)))


################################################################################
class TestVideoTpgRegisters:
    def test_no_aliased_registers(self):
        # an IntEnum silently merges members with equal values
        assert len(R.__members__) == len(set(R))


    @pytest.mark.parametrize('name, address', [
        ('Ip_Interrupt_Enable_Register', 0x08),
        ('Ip_Interrupt_Status_Register', 0x0C),
        ('Pass_through_left_boundary',   0xA0),     # passthruStartX
        ('Pass_through_upper_boundary',  0xA8),     # passthruStartY
        ('Pass_through_right_boundary',  0xB0),     # passthruEndX
        ('Pass_through_lower_boundary',  0xB8),     # passthruEndY
    ])
    def test_address_matches_amd_driver(self, name, address):
        assert R[name] == address


################################################################################
class TestVideoTpgConfig:
    def test_default_allows_everything(self, tpg):
        for pattern in BackgroundPattern:
            tpg.set_background(pattern)
        tpg.set_cross_hair(1, 2)
        tpg.configure_box(16, 0xFFFF, 0, 0)
        tpg.configure_zone_plate(1, 2, 3, 4)
        tpg.configure_pass_through(0, 10, 0, 10)
        tpg.enable_input()
        tpg.configure_size(100_000, 100_000)


    def test_every_feature_in_pattern_map_exists(self):
        config_fields = VideoTpgConfig.__dataclass_fields__
        assert all(feature in config_fields for feature in _PATTERN_FEATURE.values())


    @pytest.mark.parametrize('pattern, feature', _PATTERN_FEATURE.items())
    def test_pattern_rejected_without_feature(self, stub_bus, pattern, feature):
        tpg = tpg_without(stub_bus, **{feature: False})
        with pytest.raises(ValueError, match=feature):
            tpg.set_background(pattern)
        assert stub_bus.memory_map == {}


    @pytest.mark.parametrize('pattern', [p for p in BackgroundPattern if p not in _PATTERN_FEATURE])
    def test_unconditional_patterns_always_allowed(self, stub_bus, pattern):
        all_off = {f: False for f in set(_PATTERN_FEATURE.values()) | {'foreground_enable'}}
        tpg_without(stub_bus, **all_off).set_background(pattern)
        assert stub_bus.read_u32(R.Background_pattern_ID) == pattern


    @pytest.mark.parametrize('call', [
        lambda t: t.set_overlay(Overlay.MOVING_BOX),
        lambda t: t.set_overlay(Overlay.CROSS_HAIRS),
        lambda t: t.set_cross_hair(1, 2),
        lambda t: t.configure_box(16, 1, 2, 3),
    ], ids=['overlay_box', 'overlay_cross', 'set_cross_hair', 'configure_box'])
    def test_foreground_rejected_without_feature(self, stub_bus, call):
        with pytest.raises(ValueError, match='foreground_enable'):
            call(tpg_without(stub_bus, foreground_enable=False))
        assert stub_bus.memory_map == {}


    def test_disabling_overlay_allowed_without_foreground(self, stub_bus):
        tpg_without(stub_bus, foreground_enable=False).disable_overlay()
        assert stub_bus.read_u32(R.Overlay_ID) == Overlay.NONE


    @pytest.mark.parametrize('call', [
        lambda t: t.enable_input(),
        lambda t: t.configure_pass_through(0, 10, 0, 10),
    ], ids=['enable_input', 'configure_pass_through'])
    def test_input_features_rejected_without_axi4s_slave(self, stub_bus, call):
        with pytest.raises(ValueError, match='has_axi4s_slave'):
            call(tpg_without(stub_bus, has_axi4s_slave=False))
        assert stub_bus.memory_map == {}


    def test_zone_plate_rejected_without_feature(self, stub_bus):
        with pytest.raises(ValueError, match='zoneplate_enable'):
            tpg_without(stub_bus, zoneplate_enable=False).configure_zone_plate(1, 2, 3, 4)
        assert stub_bus.memory_map == {}


    @pytest.mark.parametrize('width, height', [(1921, 1080), (1920, 1081), (0, 1080), (1920, 0)])
    def test_size_outside_max_rejected(self, stub_bus, width, height):
        tpg = VideoTPG(stub_bus, VideoTpgConfig(max_width=1920, max_height=1080))
        with pytest.raises(ValueError):
            tpg.configure_size(width, height)
        assert stub_bus.memory_map == {}


    def test_size_at_max_accepted(self, stub_bus):
        VideoTPG(stub_bus, VideoTpgConfig(max_width=1920, max_height=1080)).configure_size(1920, 1080)
        assert stub_bus.read_u32(R.Active_width) == 1920
        assert stub_bus.read_u32(R.Active_height) == 1080


    @pytest.mark.parametrize('color', [(256, 0, 0), (0, 256, 0), (0, 0, 256), (-1, 0, 0)])
    def test_box_color_must_fit_data_width(self, stub_bus, color):
        tpg = VideoTPG(stub_bus, VideoTpgConfig(max_data_width=8))
        with pytest.raises(ValueError, match='8-bit'):
            tpg.configure_box(16, *color)
        assert stub_bus.memory_map == {}


################################################################################
class TestVideoTpg:
    def test_configure_size(self, tpg, stub_bus):
        tpg.configure_size(1280, 720)
        assert stub_bus.read_u32(R.Active_width) == 1280
        assert stub_bus.read_u32(R.Active_height) == 720


    def test_simple_setters(self, tpg, stub_bus):
        tpg.set_background(BackgroundPattern.COLOR_BARS)
        tpg.set_color_mask(ColorMask.BLUE)
        tpg.set_color_format(ColorFormat.YUV422)
        tpg.set_motion_speed(42)

        assert stub_bus.read_u32(R.Background_pattern_ID) == 0x09
        assert stub_bus.read_u32(R.Mask_ID) == 0x4
        assert stub_bus.read_u32(R.Color_format) == 0x2
        assert stub_bus.read_u32(R.Motion_speed) == 42


    @pytest.mark.parametrize('speed', [-1, 256])
    def test_motion_speed_range(self, tpg, stub_bus, speed):
        with pytest.raises(ValueError):
            tpg.set_motion_speed(speed)
        assert stub_bus.memory_map == {}


    def test_set_cross_hair_enables_overlay(self, tpg, stub_bus):
        tpg.set_cross_hair(100, 200)
        assert stub_bus.read_u32(R.Cross_hair_horizontal) == 100
        assert stub_bus.read_u32(R.Cross_hair_vertical) == 200
        assert stub_bus.read_u32(R.Overlay_ID) == Overlay.CROSS_HAIRS


    def test_configure_box_enables_overlay(self, tpg, stub_bus):
        tpg.configure_box(32, 0x10, 0x20, 0x30)
        assert stub_bus.read_u32(R.Box_size) == 32
        assert stub_bus.read_u32(R.Box_Color_R_and_Y) == 0x10
        assert stub_bus.read_u32(R.Box_Color_G_and_U) == 0x20
        assert stub_bus.read_u32(R.Box_Color_B_and_V) == 0x30
        assert stub_bus.read_u32(R.Overlay_ID) == Overlay.MOVING_BOX


    def test_configure_pass_through(self, tpg, stub_bus):
        tpg.configure_pass_through(left=1, right=2, upper=3, lower=4)
        assert stub_bus.read_u32(R.Pass_through_left_boundary) == 1
        assert stub_bus.read_u32(R.Pass_through_right_boundary) == 2
        assert stub_bus.read_u32(R.Pass_through_upper_boundary) == 3
        assert stub_bus.read_u32(R.Pass_through_lower_boundary) == 4


    def test_configure_zone_plate(self, tpg, stub_bus):
        tpg.configure_zone_plate(h_start=1, v_start=2, h_delta=3, v_delta=4)
        assert stub_bus.read_u32(R.zplate_horizontal_starting_point) == 1
        assert stub_bus.read_u32(R.zplate_vertical_starting_point) == 2
        assert stub_bus.read_u32(R.zplate_horizontal_delta) == 3
        assert stub_bus.read_u32(R.zplate_vertical_delta) == 4


    @pytest.mark.parametrize('enable, value', [(True, 1), (False, 0)])
    def test_enable_input(self, tpg, stub_bus, enable, value):
        tpg.enable_input(enable)
        assert stub_bus.read_u32(R.Enable_input) == value


    @pytest.mark.parametrize('auto_restart, ctrl', [(False, 0x01), (True, 0x81)])
    def test_start(self, tpg, recorded_writes, auto_restart, ctrl):
        tpg.start(auto_restart)
        assert recorded_writes == [(R.Control, ctrl)]


    def test_stop(self, tpg, recorded_writes):
        tpg.stop()
        assert recorded_writes == [(R.Control, 0)]
