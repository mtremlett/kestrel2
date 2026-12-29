"""The hourly table's row for lines whose two price databases disagree."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import bars, quality
from desk.lines import LINES, Line
from desk.spans import Five
from desk.store import Bar


def test_the_hourly_table_names_a_line_whose_five_minute_prices_stand_far_off_its_daily_price(
    tmp_path: Path,
) -> None:
    """RB-1120: the same day of the same line, held at two prices in the two databases."""
    spy = next(line for line in LINES if line.symbol == "SPY")
    days = [date(2026, 11, d) for d in (9, 10, 11, 12, 13, 16)]
    now = datetime.combine(date(2026, 11, 17), time(), UTC)

    def shown(name: str, before: str, line: Line = spy, short: bool = True) -> str:
        """Daily closes of 300, those before the 12th times `before`; five-minute ones of 300."""
        live = tmp_path / name / bars.LIVE
        closes = [Decimal(300) * (Decimal(before) if n < 3 else 1) for n in range(len(days))]
        rows = [Bar(d, c, c + 1, c - 1, c, 1000) for d, c in zip(days, closes, strict=True)]
        price = Decimal(300)
        with bars.writing(live, bars.Source.IBKR) as out:
            out.days(spy, rows)
            if short:
                at = [datetime(2026, 11, d.day, 20, 55, tzinfo=UTC) for d in days]
                out.five(spy, [Five(start, price, price, price, price, 10) for start in at])
        paths = {bars.HISTORY: live.with_name(bars.HISTORY), bars.LIVE: live}
        return quality.table(paths, [line], now)

    split = shown("unrecorded", "2")
    assert "short database far from long: 1, the first SPY 2026-11-09" in split, split
    under = shown("under", "0.5")
    assert "short database far from long: 1, the first SPY 2026-11-09" in under, under
    for name, before in (("agree", "1"), ("near", "1.1")):
        clean = shown(name, before)
        assert "short database far from long: 0" in clean, clean
    bare = shown("bare", "2", short=False)
    assert "short database far from long: not known, no day held by both" in bare, bare
    recorded = replace(spy, splits=frozenset({(days[3], Decimal("0.5"))}))
    told = shown("recorded", "2", recorded)
    assert f"{bars.HISTORY} recorded splits not taken: 1, the first SPY 2026-11-12" in told, told
    taken = shown("taken", "1", recorded)
    assert f"{bars.HISTORY} recorded splits not taken: 0" in taken, taken
    assert f"{bars.HISTORY} recorded splits not taken: 0" in split, split
