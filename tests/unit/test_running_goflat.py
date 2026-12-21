"""Go flat's halt is called whatever else in the step fails."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import book, gateway, goflat, kill, placing, running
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
