"""The depth command tells what is held: each line's first day, its source and its holes."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from desk import audit, bars, history
from desk.store import Bar
from lab import depth

NOW = datetime(2026, 11, 17, 2, tzinfo=UTC)
ONE = Decimal(600)


def test_the_depth_command_tells_each_held_lines_first_day_source_and_missing_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """SPY is kept from 10 November with the 12th left out; no source is asked anything.
    With no store, and for years no calendar covers, it says it cannot tell."""
    monkeypatch.setattr(history, "quiet", lambda _: True)
    monkeypatch.setattr(depth, "_series", lambda: iter(()))
    assert depth.main(tmp_path, NOW, lambda: NOW) == 0
    assert "HELD not known: no history database" in capsys.readouterr().out
    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as held:
        for symbol, year in (("SPY", 2026), ("QQQ", 1950)):
            days = [Bar(date(year, 11, d), ONE, ONE + 1, ONE - 1, ONE, 1000) for d in (10, 11, 13)]
            held.days(audit.line_of("US", symbol), days)
    assert depth.main(tmp_path, NOW, lambda: NOW) == 0
    said = capsys.readouterr().out
    assert "SPY held from 2026-11-10 (IBKR paper), 1 day missing to 2026-11-13" in said
    assert "QQQ held from 1950-11-10 (IBKR paper), missing days not known" in said
