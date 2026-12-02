import pytest
from fpga_modules import StubBus


def pytest_addoption(parser):
    parser.addoption("--bus", choices=["jtag", "uart"], default=None)
    parser.addoption("--port", default=None)   # COM port for uart
    parser.addoption("--baud", type=int, default=9600)   # uart baud rate (BAUD_RATE generic)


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
        with Jtag2Axi.open() as bus:        # disconnects / stops xsct server on exit
            yield bus
    else:
        from fpga_modules import Uart2Axi
        port = request.config.getoption("--port")
        if port is None:
            pytest.fail("--bus uart requires --port")
        bus = Uart2Axi(port, request.config.getoption("--baud"))
        try:
            yield bus
        finally:
            bus.serial.close()