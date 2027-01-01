"""The hourly table's row for recorded splits the stored prices never took."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import bars, quality
from desk.lines import LINES
from desk.store import Bar


def test_the_hourly_table_names_a_recorded_split_the_prices_never_took(tmp_path: Path) -> None:
    """RB-1120: a split on record and not in the prices held is a disagreement, named; a
    factor close to one is not judged, since a day's own move can look the same."""
    spy = next(line for line in LINES if line.symbol == "SPY")
    days = [date(2026, 11, d) for d in (9, 10, 11, 12, 13, 16)]
    now = datetime.combine(date(2026, 11, 17), time(), UTC)
    cases = (  # the jump in the prices held, the factor on record, what the row says
        ("split", "0.5", "0.5", "1, the first SPY 2026-11-12"),
        ("joined", "4", "4", "1, the first SPY 2026-11-12"),
        ("taken", "1", "0.5", "0"),
        ("near", "0.8", "0.8", "0"),
    )
    for name, jump, recorded, said in cases:
        closes = [Decimal(600) * (Decimal(jump) if n >= 3 else 1) for n in range(len(days))]
        rows = [Bar(d, c, c + 1, c - 1, c, 1000) for d, c in zip(days, closes, strict=True)]
        path = tmp_path / name / bars.LIVE
        with bars.writing(path, bars.Source.IBKR) as held:
            held.days(spy, rows)
        line = replace(spy, splits=frozenset({(days[3], Decimal(recorded))}))
        shown = quality.table({"live": path}, [line], now)
        assert f"live recorded splits not taken: {said}" in shown, shown
