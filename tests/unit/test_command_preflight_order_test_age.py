"""The morning's check, through its own command, never says READY on an order test older than the
last day a market traded (TRD-15): a test missed on one trading day is enough."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
import test_command as tc

from desk import command

TUE = tc.MON + timedelta(days=1)


def test_an_order_test_missed_on_the_last_trading_day_is_never_ready(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """On Tuesday morning Friday's order test is refused, on the paper door too, and Monday's
    is taken; a weekend with no market open ages none (test_command.py has Monday's)."""
    tc._world(monkeypatch)
    runs = tmp_path / "conformance"
    runs.mkdir()
    (runs / "trades-london-20261113-1005.csv").write_text("at,step\n", encoding="utf-8")
    assert tc._run(tmp_path, TUE, "--preflight", **tc.KEYS) == 1, "Friday's test read as ready"
    line = capsys.readouterr().out
    assert "NOT READY" in line and f"{command.ORDER_TEST}: ValueError: " in line, line
    assert "is 4 days old, of Fri 13 Nov, none since Mon 16 Nov" in line, line
    (runs / "trades-london-20261116-1005.csv").write_text("at,step\n", encoding="utf-8")
    tc._run(tmp_path, TUE, "--preflight", **tc.KEYS)
    line = capsys.readouterr().out
    assert f"{command.ORDER_TEST}: the newest conformance run is 1 days old" in line, line
