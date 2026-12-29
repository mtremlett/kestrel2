"""The one judge of a dollar day on entry (RB-919): a plain pound fund's day that stands from the
days held either side by that day's pound rate is refused, whatever source those days came from."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars
from desk.lines import LINES, POUND
from desk.store import Bar

BY = {line.symbol: line for line in LINES}
DAY = date(2026, 12, 8)  #: a Tuesday, London open


def _bar(close: str, on: int = 0) -> Bar:
    return Bar(DAY + timedelta(on), *(Decimal(close),) * 4, 1000)


def test_a_pound_funds_dollar_day_is_refused_beside_archive_days_and_a_geared_fall_is_kept(
    tmp_path: Path,
) -> None:
    """A dollar day (by the pound's 1.5, up or down) entered beside the archive's or a backfill's
    days is refused and named; a geared fund's fall by the same rate, a plain fund's rise of a
    fifth and a dollar line's move of the same size are kept."""
    cases = (
        (BY["IITU"], bars.Source.ARCHIVE, "150", 0),
        (BY["IITU"], bars.Source.ARCHIVE, "66.67", 0),
        (BY["VUAG"], bars.Source.BACKFILL, "150", 0),
        (BY["3LGO"], bars.Source.ARCHIVE, "66.67", 1),
        (BY["VUAG"], bars.Source.ARCHIVE, "120", 1),
        (BY["AAPL"], bars.Source.ARCHIVE, "150", 1),
    )
    for n, (line, beside, close, kept) in enumerate(cases):
        store = tmp_path / str(n) / bars.LIVE
        store.parent.mkdir()
        with bars.writing(store, bars.Source.IBKR) as held:
            held.days(POUND, [_bar("1.5", on) for on in (-1, 0, 1)])
        with bars.writing(store, beside) as held:
            assert held.days(line, [_bar("100", -1), _bar("100", 1)]) == 2
        with bars.writing(store, bars.Source.ARCHIVE) as held:
            assert held.days(line, [_bar(close)]) == kept, (line.symbol, beside, close)
            if not kept:
                told = held.astray[0]
                assert line.symbol in told and str(DAY) in told and "pound" in told, told


def test_a_geared_funds_untraded_dollar_day_is_refused_and_a_traded_one_kept(
    tmp_path: Path,
) -> None:
    """5QQQ's untraded day by the pound's 1.5 beside held days, up or down, is refused and named;
    the same day traded is kept."""
    cases = (("150", 0, 0), ("66.67", 0, 0), ("150", 1000, 1), ("66.67", 1000, 1))
    for n, (close, volume, kept) in enumerate(cases):
        store = tmp_path / str(n) / bars.LIVE
        store.parent.mkdir()
        with bars.writing(store, bars.Source.IBKR) as held:
            held.days(POUND, [_bar("1.5", on) for on in (-1, 0, 1)])
        with bars.writing(store, bars.Source.ARCHIVE) as held:
            assert held.days(BY["5QQQ"], [_bar("100", -1), _bar("100", 1)]) == 2
        with bars.writing(store, bars.Source.ARCHIVE) as held:
            day = Bar(DAY, *(Decimal(close),) * 4, volume)
            assert held.days(BY["5QQQ"], [day]) == kept, (close, volume)
            if not kept:
                told = held.astray[0]
                assert "5QQQ" in told and str(DAY) in told and "pound" in told, told
