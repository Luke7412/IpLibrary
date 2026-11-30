# interfaces__vga/sw/tests/test_vga.py
import pytest
from fpga_modules import Identifier


################################################################################
def test_config_writes_registers(stub_bus):
    identifier = Identifier(stub_bus)
    print("data", repr(identifier.get_module_id()))
    # vga.configure(...)
    # assert stub_bus.read_i32(0x04) == ...


@pytest.mark.hardware
def test_identifier_readback(hw_bus):
    ...