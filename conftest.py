import pytest
from fpga_modules import StubBus


def pytest_addoption(parser):
    parser.addoption("--bus", choices=["jtag", "uart"], default=None)
    parser.addoption("--port", default=None)   # COM port for uart


@pytest.fixture
def stub_bus():
    return StubBus()


@pytest.fixture(scope="session")
def hw_bus(request):
    kind = request.config.getoption("--bus")
    if kind is None:
        pytest.skip("no --bus given")
    if kind == "jtag":
        from fpga_modules import Jtag2Axi
        bus = Jtag2Axi()
    else:
        from fpga_modules import Uart2Axi
        bus = Uart2Axi(request.config.getoption("--port"))
    yield bus
    # close/disconnect here if the drivers support it