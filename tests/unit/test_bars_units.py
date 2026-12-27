"""The one writer's judgement of a daily bar against the days beside it (desk.bars_units)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars
from desk.bars import Source
from desk.lines import Line
from desk.store import Bar


def _bar(day: date, close: str) -> Bar:
    price = Decimal(close)
    return Bar(day, price, price, price, price, 1000)


def test_a_first_fill_is_judged_against_the_days_given_beside_it_not_only_those_held(
    tmp_path: Path,
) -> None:
    """Part of RB-854: 3SMH's first day, 14 Dec 2021, is kept at 0.0333 among days of 3.33,
    because a line written whole for the first time has no held day to be judged against. A day
    over three times off every day given beside it is named and never kept; a 3x fund's real
    fall of 55% and a recorded split land."""
    days = [d for d in (date(2021, 12, 14) + timedelta(n) for n in range(14)) if d.weekday() < 5]
    line = Line("3SMH", "LSE", "GBP", 3)
    closes = ["0.0333" if n == 0 else "1.50" if n == 5 else "3.33" for n in range(len(days))]
    with bars.writing(tmp_path / bars.LIVE, Source.ARCHIVE) as round_:
        round_.daily(line, [_bar(d, c) for d, c in zip(days, closes, strict=True)])
        told = list(round_.astray)
    kept = {bar.day: bar.close for bar in bars.daily(tmp_path / bars.LIVE, line)}
    assert days[0] not in kept and any(str(days[0]) in why for why in told)
    assert kept[days[5]] == Decimal("1.5") and len(kept) == len(days) - 1
    split = replace(line, symbol="3SMX", splits=frozenset({(days[3], Decimal(10))}))
    tenth = [_bar(d, "3.33" if n < 3 else "0.333") for n, d in enumerate(days)]
    with bars.writing(tmp_path / bars.LIVE, Source.ARCHIVE) as round_:
        round_.daily(split, tenth)
    assert len(bars.daily(tmp_path / bars.LIVE, split)) == len(days)
    edge = replace(line, symbol="3SME", splits=frozenset({(days[1], Decimal(10))}))
    ends = [_bar(days[0], "3.33"), _bar(days[1], "0.333"), _bar(days[2], "0.333")]
    with bars.writing(tmp_path / bars.LIVE, Source.ARCHIVE) as round_:
        round_.daily(edge, ends)
    assert len(bars.daily(tmp_path / bars.LIVE, edge)) == 3
