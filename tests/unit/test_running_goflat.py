"""Go flat's halt is called whatever else in the step fails."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import book, day, gateway, goflat, kill, placing, running
from desk.broker import Fill


@pytest.mark.parametrize("fault", ["the ledger", "the drill"])
def test_go_flat_halts_buying_on_a_step_whose_ledger_or_drill_fails_and_sells_nothing_on_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    monkeypatch.setattr(running, "_listed", Mock(return_value={}))
    cancel, sale = Mock(return_value=()), Mock()
    monkeypatch.setattr(placing.Paper, "cancel", cancel)
    monkeypatch.setattr(book, "send", sale)
    broken: tuple[type[Exception], str]
    if fault == "the ledger":
        broken = (ValueError, "no pound to trust")
        desk = _desk(tmp_path, Mock(side_effect=ValueError(broken[1])))[0]
    else:
        broken = (kill.Failed, "a promise broken")
        desk = _desk(tmp_path)[0]
        monkeypatch.setattr(book, "collect", Mock())
        monkeypatch.setattr(kill, "drill", Mock(side_effect=kill.Failed(broken[1])))
    book._record(tmp_path, [Fill("e1", "20261112-r-IITU", "IITU", 3, Decimal(36), MON.date())])
    (tmp_path / goflat.FLAG).touch()

    with pytest.raises(broken[0], match=broken[1]):  # the fault is still the step's own error
        running.step(desk, MON)

    assert goflat.called(tmp_path), "the flag is there and buying is not halted"
    assert cancel.called, "the working buys were not cancelled"
    assert not sale.called, "a sale went on a step whose ledger or drill had failed"


def test_go_flat_halts_buying_on_a_step_whose_listings_cannot_be_read_and_sells_nothing_on_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A listing that cannot be read still leaves go flat's halt called: buying halted, the
    working buys cancelled, nothing sold, and the listing's own error raised."""
    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    monkeypatch.setattr(running, "_listed", Mock(side_effect=OSError("listings not read")))
    cancel, sale = Mock(return_value=()), Mock()
    monkeypatch.setattr(placing.Paper, "cancel", cancel)
    monkeypatch.setattr(book, "send", sale)
    desk = _desk(tmp_path)[0]
    book._record(tmp_path, [Fill("e1", "20261112-r-IITU", "IITU", 3, Decimal(36), MON.date())])
    (tmp_path / goflat.FLAG).touch()

    with pytest.raises(OSError, match="listings not read"):  # the fault is still the step's own
        running.step(desk, MON)

    assert goflat.called(tmp_path), "the flag is there and buying is not halted"
    assert cancel.called, "the working buys were not cancelled"
    assert not sale.called, "a sale went on a step whose listings could not be read"


def test_go_flat_halts_buying_on_a_step_whose_day_records_cannot_be_read_and_sells_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Day records that cannot be read still leave go flat's halt called: buying halted, the
    working buys cancelled, nothing sold, and the records' own error raised."""
    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    monkeypatch.setattr(running, "_listed", Mock(return_value={}))
    cancel, sale = Mock(return_value=()), Mock()
    monkeypatch.setattr(placing.Paper, "cancel", cancel)
    monkeypatch.setattr(book, "send", sale)
    desk = _desk(tmp_path)[0]
    book._record(tmp_path, [Fill("e1", "20261112-r-IITU", "IITU", 3, Decimal(36), MON.date())])
    (tmp_path / goflat.FLAG).touch()
    monkeypatch.setattr(day, "records", Mock(side_effect=ValueError("not the desk's records")))

    with pytest.raises(ValueError, match="not the desk's records"):  # still the step's own fault
        running.step(desk, MON)

    assert goflat.called(tmp_path), "the flag is there and buying is not halted"
    assert cancel.called, "the working buys were not cancelled"
    assert not sale.called, "a sale went on a step whose day records could not be read"
