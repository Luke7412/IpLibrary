from __future__ import annotations

import re
from pathlib import Path

import pytest
from fpga_modules import FrequencyCounter
from fpga_modules.frequency_counter import frequency_counter as fc_module

R = FrequencyCounter.Registers
HDL = (Path(__file__).parents[2] / 'src' / 'frequency_counter.sv').read_text()


def status(count: int, overflow: bool = False, updated: bool = True) -> int:
    """Status register value as frequency_counter.sv builds it: {updated, overflow, cnt[15:0]}."""
    return (int(updated) << 17) | (int(overflow) << 16) | count


def gate_time(div: int) -> float:
    """Gate time in seconds: div_toggle counts down 2**(4*div)-1 .. 0 in 1 us steps."""
    return 1e-6 * 2 ** (4 * div)


@pytest.fixture
def counter(stub_bus):
    return FrequencyCounter(stub_bus)


@pytest.fixture
def sleeps(monkeypatch):
    calls = []
    monkeypatch.setattr(fc_module, 'sleep', calls.append)
    return calls


class StatusQueue(list[int]):
    """Values returned by successive Status reads, plus how many reads were made."""
    reads = 0


@pytest.fixture
def status_reads(stub_bus, monkeypatch):
    queue = StatusQueue()
    original = stub_bus.read_u32

    def read_u32(address):
        if address == R.Status:
            queue.reads += 1
            return queue.pop(0)
        return original(address)

    monkeypatch.setattr(stub_bus, 'read_u32', read_u32)
    return queue


################################################################################
class TestFrequencyCounterHdl:
    @pytest.mark.parametrize('register, pattern', [
        (R.ModuleId, r"'h00\s*:\s*ctrl_rdata\s*<=\s*'hDEADBEEF"),
        (R.DivSel,   r"'h04\s*:\s*ctrl_rdata\s*<=\s*reg_div"),
        (R.Status,   r"'h08\s*:\s*begin"),
    ])
    def test_register_address_matches_hdl(self, register, pattern):
        assert re.search(pattern, HDL)
        assert f"'h{register:02X}" in pattern


    def test_div_sel_is_writable(self):
        assert re.search(r"'h04\s*:\s*begin\s*reg_div\s*<=\s*ctrl_wdata", HDL)


    def test_status_layout_matches_hdl(self):
        assert re.search(r'FREQ_CNT_WIDTH\s*=\s*16', HDL)
        assert re.search(r'\{reg_updated,\s*reg_freq_overflow,\s*reg_freq_cnt\}', HDL)


    def test_gate_reload_matches_driver_gate_time(self):
        # Down-counter reloads to 2**(4*div)-1 and toggles req at 0 -> gate of 2**(4*div) us
        assert re.search(r'div_toggle\s*<=\s*\(1\s*<<\s*4\s*\*\s*reg_div\)\s*-\s*1', HDL)


    def test_div_range_fits_div_toggle_width(self):
        match = re.search(r'logic\s*\[(\d+):0\]\s*div_toggle', HDL)
        assert match
        width = int(match.group(1)) + 1
        valid_divs = [d for d in range(8) if 4 * d <= width]    # reload 2**(4d)-1 needs 4d bits
        assert valid_divs == list(range(6))


################################################################################
class TestFrequencyCounterRegisters:
    def test_div_unknown_after_init(self, counter):
        assert counter.div is None


    def test_get_module_id(self, counter, stub_bus):
        stub_bus.write_u32(R.ModuleId, 0xDEADBEEF)
        assert counter.get_module_id() == 0xDEADBEEF


    @pytest.mark.parametrize('div', range(6))
    def test_set_div_writes_register(self, counter, stub_bus, div):
        counter.set_div(div)
        assert stub_bus.read_u32(R.DivSel) == div
        assert counter.div == div


    def test_set_div_clears_updated_with_dummy_read(self, counter, status_reads):
        status_reads.append(status(123))
        counter.set_div(1)
        assert status_reads.reads == 1


    @pytest.mark.parametrize('div', [-1, 6, 7])
    def test_set_div_rejects_invalid_value(self, counter, stub_bus, div):
        with pytest.raises(ValueError):
            counter.set_div(div)
        assert stub_bus.memory_map == {}
        assert counter.div is None


    def test_get_div_reads_and_caches(self, counter, stub_bus):
        stub_bus.write_u32(R.DivSel, 3)
        assert counter.get_div() == 3
        assert counter.div == 3


    @pytest.mark.parametrize('value, expected', [
        (status(0, False, False),     (0, False, False)),
        (status(0xFFFF, False, True), (0xFFFF, False, True)),
        (status(1234, True, False),   (1234, True, False)),
        (status(1234, True, True),    (1234, True, True)),
    ])
    def test_get_next_value_decodes_status(self, counter, status_reads, value, expected):
        status_reads.append(value)
        assert counter.get_next_value() == expected


################################################################################
class TestFrequencyCounterGetFrequency:
    @pytest.fixture
    def with_div(self, counter, status_reads):
        """Set div through the driver, consuming the dummy Status read of set_div."""
        def apply(div: int) -> None:
            status_reads.append(status(0, updated=False))
            counter.set_div(div)
            status_reads.reads = 0
        return apply


    @pytest.mark.parametrize('div', range(6))
    def test_scales_count_by_gate_time(self, counter, with_div, status_reads, sleeps, div):
        with_div(div)
        status_reads.append(status(1000))

        freq, updated = counter.get_frequency()

        assert freq == pytest.approx(1000 / gate_time(div))
        assert updated is True


    def test_waits_one_gate_time_before_first_read(self, counter, with_div, status_reads, sleeps):
        with_div(3)
        status_reads.append(status(50))

        counter.get_frequency()

        assert status_reads.reads == 1
        assert sleeps == [pytest.approx(gate_time(3))]


    def test_retries_once_when_not_updated(self, counter, with_div, status_reads, sleeps):
        with_div(2)
        status_reads.extend([status(10, updated=False), status(20)])

        freq, updated = counter.get_frequency()

        assert sleeps == [pytest.approx(gate_time(2))] * 2
        assert freq == pytest.approx(20 / gate_time(2))
        assert updated is True


    def test_reports_stale_value_after_two_attempts(self, counter, with_div, status_reads, sleeps):
        with_div(0)
        status_reads.extend([status(10, updated=False), status(11, updated=False)])

        freq, updated = counter.get_frequency()

        assert status_reads.reads == 2
        assert updated is False
        assert freq == pytest.approx(11 / gate_time(0))


    @pytest.mark.parametrize('updated', [True, False])
    def test_overflow_returns_none(self, counter, with_div, status_reads, sleeps, updated):
        with_div(0)
        status_reads.extend([status(0xFFFF, overflow=True, updated=updated)] * 2)

        freq, _ = counter.get_frequency()

        assert freq is None


    def test_uses_hardware_div_when_not_set_by_driver(self, counter, stub_bus, status_reads, sleeps):
        stub_bus.write_u32(R.DivSel, 2)          # set by an earlier session / other tool
        status_reads.append(status(1000))

        freq, _ = counter.get_frequency()

        assert counter.div == 2
        assert freq == pytest.approx(1000 / gate_time(2))


################################################################################
@pytest.mark.hardware
def test_frequency_counter_readback(hw_bus):
    ...
