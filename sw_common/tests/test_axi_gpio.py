from __future__ import annotations

import pytest
from fpga_modules.axi_gpio import AxiGpio, AxiGpioConfig

################################################################################
R = AxiGpio.Registers


@pytest.fixture
def gpio(stub_bus):
    """Dual-channel instance, so both channels are accessible."""
    return AxiGpio(stub_bus, AxiGpioConfig(is_dual=True))


@pytest.fixture
def recorded_writes(stub_bus, monkeypatch):
    writes = []
    monkeypatch.setattr(stub_bus, 'write_u32', lambda addr, val: writes.append((addr, val)))
    return writes


CHANNEL_REGS = [
    (1, R.gpio_data, R.gpio_tri),
    (2, R.gpio2_data, R.gpio2_tri),
]

ALL_CALLS = pytest.mark.parametrize('call', [
    lambda g, ch: g.write(ch, 0),
    lambda g, ch: g.read(ch),
    lambda g, ch: g.set_tristate(ch, 0),
    lambda g, ch: g.read_tristate(ch),
    lambda g, ch: g.reset(ch),
], ids=['write', 'read', 'set_tristate', 'read_tristate', 'reset'])


################################################################################
class TestAxiGpioConfig:
    def test_defaults_match_ip_defaults(self):
        cfg = AxiGpioConfig()
        assert cfg.is_dual is False
        assert cfg.interrupt_present is False
        assert (cfg.gpio_width, cfg.gpio2_width) == (32, 32)
        assert (cfg.dout_default, cfg.tri_default) == (0x00000000, 0xFFFFFFFF)
        assert (cfg.dout_default2, cfg.tri_default2) == (0x00000000, 0xFFFFFFFF)


    def test_is_immutable(self):
        with pytest.raises(AttributeError):
            AxiGpioConfig().is_dual = True


################################################################################
class TestAxiGpio:
    def test_default_config(self, stub_bus):
        assert AxiGpio(stub_bus).config == AxiGpioConfig()


    @pytest.mark.parametrize('channel, data_reg, tri_reg', CHANNEL_REGS)
    def test_channel_maps_to_registers(self, gpio, stub_bus, channel, data_reg, tri_reg):
        gpio.write(channel, 0x11223344)
        gpio.set_tristate(channel, 0xAABBCCDD)

        assert stub_bus.read_u32(data_reg) == 0x11223344
        assert stub_bus.read_u32(tri_reg) == 0xAABBCCDD


    @pytest.mark.parametrize('channel, data_reg, tri_reg', CHANNEL_REGS)
    def test_read_back(self, gpio, stub_bus, channel, data_reg, tri_reg):
        stub_bus.write_u32(data_reg, 0x0000BEEF)
        stub_bus.write_u32(tri_reg, 0x0000F00F)

        assert gpio.read(channel) == 0x0000BEEF
        assert gpio.read_tristate(channel) == 0x0000F00F


    def test_channels_are_independent(self, gpio):
        gpio.write(1, 0x1)
        gpio.write(2, 0x2)
        assert gpio.read(1) == 0x1
        assert gpio.read(2) == 0x2


    @ALL_CALLS
    @pytest.mark.parametrize('channel', [0, 3, -1])
    def test_invalid_channel_rejected(self, gpio, stub_bus, call, channel):
        with pytest.raises(ValueError, match='Invalid channel'):
            call(gpio, channel)
        assert stub_bus.memory_map == {}


    @ALL_CALLS
    def test_channel_2_rejected_when_not_dual(self, stub_bus, call):
        gpio = AxiGpio(stub_bus, AxiGpioConfig(is_dual=False))
        with pytest.raises(ValueError, match='C_IS_DUAL'):
            call(gpio, 2)
        assert stub_bus.memory_map == {}


    def test_channel_1_works_when_not_dual(self, stub_bus):
        gpio = AxiGpio(stub_bus)
        gpio.write(1, 0x5A)
        assert gpio.read(1) == 0x5A


    def test_reset_uses_ip_defaults(self, gpio, recorded_writes):
        gpio.reset(1)
        assert recorded_writes == [(R.gpio_tri, 0xFFFFFFFF), (R.gpio_data, 0x00000000)]


    @pytest.mark.parametrize('channel, data_reg, tri_reg, tri, dout', [
        (1, R.gpio_data, R.gpio_tri, 0x0000FF00, 0x000000A5),
        (2, R.gpio2_data, R.gpio2_tri, 0x00F0F0F0, 0x0000005A),
    ])
    def test_reset_uses_configured_defaults(self, stub_bus, recorded_writes,
                                            channel, data_reg, tri_reg, tri, dout):
        cfg = AxiGpioConfig(is_dual=True,
                            tri_default=0x0000FF00, dout_default=0x000000A5,
                            tri_default2=0x00F0F0F0, dout_default2=0x0000005A)
        AxiGpio(stub_bus, cfg).reset(channel)

        # tri-state first so outputs don't glitch while the data register changes
        assert recorded_writes == [(tri_reg, tri), (data_reg, dout)]
