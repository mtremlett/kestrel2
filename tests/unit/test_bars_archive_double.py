"""The free archive's single day of about double, or half, is not kept."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, bars_refused
from desk.lines import LINES
from desk.store import Bar

DAY = date(2026, 12, 8)
ON_DAY = frozenset({(DAY, Decimal(2))})
SPY = next(line for line in LINES if line.symbol == "SPY")


def _bar(close: str, on: int = 0) -> Bar:
    return Bar(DAY + timedelta(on), *(Decimal(close),) * 4, 1000)


def test_an_archive_day_about_double_both_its_neighbours_is_not_kept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-523: a day far from both its neighbours, which agree, is no price of the line."""
    store = tmp_path / bars.LIVE
    with bars.writing(store, bars.Source.ARCHIVE) as held:
        held.days(SPY, [_bar("12.04", -1), _bar("12.03"), _bar("12.02", 1)])
    for close in ("25.92", "5.4"):
        with bars.writing(store, bars.Source.ARCHIVE) as held:
            held.days(SPY, [_bar(close)])
            bars_refused.tell(held.astray, [])
        told = capsys.readouterr().err
        assert "SPY" in told and str(DAY) in told, close
        assert "FAULT" not in told, "a soundly held day re-answered is noted, no fault"
        assert [b.close for b in bars.daily(store, SPY)][1] == Decimal("12.03"), close
    with bars.writing(store, bars.Source.ARCHIVE) as held:
        held.days(SPY, [_bar("12.5")])
    assert [b.close for b in bars.daily(store, SPY)][1] == Decimal("12.5")


def test_a_day_not_yet_held_is_a_fault_and_the_rule_leaves_other_days_as_before(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The broker's price, a geared line, a stretch, a move that stays or is recorded: kept."""
    cases = [
        (SPY, bars.Source.ARCHIVE, ["25.92"], "12.02", 0),
        (SPY, bars.Source.IBKR, ["25.92"], "12.02", 1),
        (replace(SPY, leverage=3), bars.Source.ARCHIVE, ["25.92"], "12.02", 1),
        (SPY, bars.Source.ARCHIVE, ["6", "6.01"], "12.02", 2),
        (SPY, bars.Source.ARCHIVE, ["25.92"], "25.9", 1),
        (replace(SPY, splits=ON_DAY), bars.Source.ARCHIVE, ["25.92"], "12.02", 1),
        (replace(SPY, real_moves=ON_DAY), bars.Source.ARCHIVE, ["25.92"], "12.02", 1),
    ]
    for case, (line, source, closes, after, landed) in enumerate(cases):
        store = tmp_path / str(case) / bars.LIVE
        with bars.writing(store, bars.Source.ARCHIVE) as held:
            held.days(line, [_bar("12.04", -1)])
        with bars.writing(store, bars.Source.IBKR) as held:
            held.days(line, [_bar(after, 2)])
        with bars.writing(store, source) as held:
            given = [_bar(close, on) for on, close in enumerate(closes)]
            assert held.days(line, given) == landed, case
        assert ("FAULT" in capsys.readouterr().err) is (landed == 0), case
