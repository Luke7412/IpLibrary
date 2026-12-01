################################################################################
# Driver for: Video Test Pattern Generator LogiCORE IP Product Guide (PG103)
# ref:
#   - https://docs.amd.com/r/en-US/v_tpg/Introduction
#   - https://github.com/Xilinx/embeddedsw/tree/master/XilinxProcessorIPLib/drivers/v_tpg
################################################################################


from dataclasses import dataclass
from enum import IntEnum

from .bus import Bus
from .module import Module


################################################################################
class ColorFormat(IntEnum):
    RGB = 0x0
    YUV444 = 0x1
    YUV422 = 0x2
    YUV420 = 0x3


class ColorMask(IntEnum):
    NONE = 0x0
    RED = 0x1
    GREEN = 0x2
    BLUE = 0x4


class BackgroundPattern(IntEnum):
    PASSTHROUGH              = 0x00
    HORIZONTAL_RAMP          = 0x01
    VERTICAL_RAMP            = 0x02
    TEMPORAL_RAMP            = 0x03
    SOLID_RED                = 0x04
    SOLID_GREEN              = 0x05
    SOLID_BLUE               = 0x06
    SOLID_BLACK              = 0x07
    SOLID_WHITE              = 0x08
    COLOR_BARS               = 0x09
    ZONE_PLATE               = 0x0A
    TARTAN_COLOR_BARS        = 0x0B
    CROSS_HATCH              = 0x0C
    COLOR_SWEEP              = 0x0D
    DIAGONAL_RAMP            = 0x0E
    CHECKERBOARD             = 0x0F
    PRBS                     = 0x10
    DISPLAYPORT_COLOR_RAMP   = 0x11
    DISPLAYPORT_STRIPES      = 0x12
    DISPLAYPORT_COLOR_SQUARE = 0x13


class Overlay(IntEnum):
    NONE        = 0x0
    MOVING_BOX  = 0x1
    CROSS_HAIRS = 0x2


################################################################################
@dataclass(frozen=True)
class VideoTpgConfig:
    """Build-time options of the TPG IP instance (mirrors XV_tpg_Config of the AMD driver).

    Defaults enable every feature and skip the size checks. Set the values of
    your Vivado build to let the driver reject calls the IP doesn't support.
    """
    has_axi4s_slave: bool = True        # video input: pass-through, enable_input
    pix_per_clk: int = 1
    max_width: int | None = None        # None: not checked
    max_height: int | None = None       # None: not checked
    max_data_width: int = 16            # bits per color component
    solid_color_enable: bool = True
    ramp_enable: bool = True
    color_bar_enable: bool = True
    display_port_enable: bool = True
    color_sweep_enable: bool = True
    zoneplate_enable: bool = True
    foreground_enable: bool = True      # overlays: moving box, cross hairs


# Config field each background pattern depends on. Patterns not listed are always available.
_PATTERN_FEATURE: dict[BackgroundPattern, str] = {
    BackgroundPattern.PASSTHROUGH:              'has_axi4s_slave',
    BackgroundPattern.HORIZONTAL_RAMP:          'ramp_enable',
    BackgroundPattern.VERTICAL_RAMP:            'ramp_enable',
    BackgroundPattern.TEMPORAL_RAMP:            'ramp_enable',
    BackgroundPattern.DIAGONAL_RAMP:            'ramp_enable',
    BackgroundPattern.SOLID_RED:                'solid_color_enable',
    BackgroundPattern.SOLID_GREEN:              'solid_color_enable',
    BackgroundPattern.SOLID_BLUE:               'solid_color_enable',
    BackgroundPattern.SOLID_BLACK:              'solid_color_enable',
    BackgroundPattern.SOLID_WHITE:              'solid_color_enable',
    BackgroundPattern.COLOR_BARS:               'color_bar_enable',
    BackgroundPattern.TARTAN_COLOR_BARS:        'color_bar_enable',
    BackgroundPattern.ZONE_PLATE:               'zoneplate_enable',
    BackgroundPattern.COLOR_SWEEP:              'color_sweep_enable',
    BackgroundPattern.DISPLAYPORT_COLOR_RAMP:   'display_port_enable',
    BackgroundPattern.DISPLAYPORT_STRIPES:      'display_port_enable',
    BackgroundPattern.DISPLAYPORT_COLOR_SQUARE: 'display_port_enable',
}


################################################################################
class VideoTPG(Module):
    class Registers(IntEnum):
        Control                          = 0x0000
        Global_Interrupt_Enable          = 0x0004
        Ip_Interrupt_Enable_Register     = 0x0008
        Ip_Interrupt_Status_Register     = 0x000C
        Active_height                    = 0x0010
        Active_width                     = 0x0018
        Background_pattern_ID            = 0x0020
        Overlay_ID                       = 0x0028
        Mask_ID                          = 0x0030
        Motion_speed                     = 0x0038   # [7:0]
        Color_format                     = 0x0040
        Cross_hair_horizontal            = 0x0048
        Cross_hair_vertical              = 0x0050
        zplate_horizontal_starting_point = 0x0058
        zplate_horizontal_delta          = 0x0060
        zplate_vertical_starting_point   = 0x0068
        zplate_vertical_delta            = 0x0070
        Box_size                         = 0x0078
        Box_Color_R_and_Y                = 0x0080
        Box_Color_G_and_U                = 0x0088
        Box_Color_B_and_V                = 0x0090
        Enable_input                     = 0x0098
        Pass_through_left_boundary       = 0x00A0   # passthruStartX
        Pass_through_upper_boundary      = 0x00A8   # passthruStartY
        Pass_through_right_boundary      = 0x00B0   # passthruEndX
        Pass_through_lower_boundary      = 0x00B8   # passthruEndY
        Display_port_dynamic_change      = 0x00C0
        Display_port_YUV_coefficients    = 0x00C8
        Field_ID                         = 0x00D0
        Back_Motion_Enable               = 0x00D8

    def __init__(self, bus: Bus, config: VideoTpgConfig = VideoTpgConfig()):
        super().__init__(bus)
        self.config = config

    def configure_size(self, width: int, height: int) -> None:
        max_w, max_h = self.config.max_width, self.config.max_height
        if max_w is not None and not 0 < width <= max_w:
            raise ValueError(f'width {width} outside [1:{max_w}]')
        if max_h is not None and not 0 < height <= max_h:
            raise ValueError(f'height {height} outside [1:{max_h}]')
        self.bus.write_u32(self.Registers.Active_width, width)
        self.bus.write_u32(self.Registers.Active_height, height)

    def set_background(self, pattern: BackgroundPattern) -> None:
        feature = _PATTERN_FEATURE.get(pattern)
        if feature is not None:
            self._require(feature, f'background pattern {pattern.name}')
        self.bus.write_u32(self.Registers.Background_pattern_ID, pattern)

    def set_overlay(self, overlay: Overlay) -> None:
        if overlay != Overlay.NONE:
            self._require('foreground_enable', f'overlay {overlay.name}')
        self.bus.write_u32(self.Registers.Overlay_ID, overlay)

    def set_color_mask(self, mask: ColorMask) -> None:
        self.bus.write_u32(self.Registers.Mask_ID, mask)

    def set_motion_speed(self, speed: int) -> None:
        # applies to ramps, box and zone plate
        if not 0 <= speed <= 255:
            raise ValueError("speed must be in [0:255]")
        self.bus.write_u32(self.Registers.Motion_speed, speed)

    def set_color_format(self, format: ColorFormat) -> None:
        self.bus.write_u32(self.Registers.Color_format, format)

    def disable_overlay(self) -> None:
        self.set_overlay(Overlay.NONE)

    def set_cross_hair(self, horizontal: int, vertical: int) -> None:
        self._require('foreground_enable', 'cross hairs')
        self.bus.write_u32(self.Registers.Cross_hair_horizontal, horizontal)
        self.bus.write_u32(self.Registers.Cross_hair_vertical, vertical)
        self.set_overlay(Overlay.CROSS_HAIRS)

    def configure_box(self, size: int, r_y: int, g_u: int, b_v: int) -> None:
        self._require('foreground_enable', 'moving box')
        max_component = (1 << self.config.max_data_width) - 1
        for name, value in (('r_y', r_y), ('g_u', g_u), ('b_v', b_v)):
            if not 0 <= value <= max_component:
                raise ValueError(f'{name}={value} outside [0:{max_component}] '
                                 f'for {self.config.max_data_width}-bit components')
        self.bus.write_u32(self.Registers.Box_size, size)
        self.bus.write_u32(self.Registers.Box_Color_R_and_Y, r_y)
        self.bus.write_u32(self.Registers.Box_Color_G_and_U, g_u)
        self.bus.write_u32(self.Registers.Box_Color_B_and_V, b_v)
        self.set_overlay(Overlay.MOVING_BOX)

    def configure_pass_through(self, left: int, right: int, upper: int, lower: int) -> None:
        self._require('has_axi4s_slave', 'pass-through')
        self.bus.write_u32(self.Registers.Pass_through_left_boundary, left)
        self.bus.write_u32(self.Registers.Pass_through_right_boundary, right)
        self.bus.write_u32(self.Registers.Pass_through_upper_boundary, upper)
        self.bus.write_u32(self.Registers.Pass_through_lower_boundary, lower)

    def configure_zone_plate(self, h_start: int, v_start: int, h_delta: int, v_delta: int) -> None:
        self._require('zoneplate_enable', 'zone plate')
        self.bus.write_u32(self.Registers.zplate_horizontal_starting_point, h_start)
        self.bus.write_u32(self.Registers.zplate_horizontal_delta, h_delta)
        self.bus.write_u32(self.Registers.zplate_vertical_starting_point, v_start)
        self.bus.write_u32(self.Registers.zplate_vertical_delta, v_delta)

    def enable_input(self, enable: bool = True) -> None:
        self._require('has_axi4s_slave', 'video input')
        self.bus.write_u32(self.Registers.Enable_input, int(enable))

    def start(self, auto_restart: bool = False) -> None:
        ctrl = 1    # start
        ctrl |= int(auto_restart) << 7
        self.bus.write_u32(self.Registers.Control, ctrl)

    def stop(self) -> None:
        self.bus.write_u32(self.Registers.Control, 0)

    def _require(self, feature: str, what: str) -> None:
        if not getattr(self.config, feature):
            raise ValueError(f'{what} not available: IP built without {feature}')
