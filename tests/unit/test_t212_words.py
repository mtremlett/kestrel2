"""Contract tests for desk.t212_words: a late price is said late, first (his 22 Dec)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from desk.lines import Line
from desk.spans import Timed
from desk.t212_words import dated

LINE = Line("TST", "LSE", "GBP", 3, isin="IE00BK5BR626")
TODAY = date(2026, 12, 21)
AT = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)


def _at(day: date, clock: time, *ohlc: str | Decimal) -> Timed:
    o, h, low, c = (Decimal(x) for x in ohlc)
    return Timed("1m", datetime.combine(day, clock, UTC), o, h, low, c, 100)


def test_a_price_over_five_minutes_old_is_late_and_one_with_no_time_is_not_known() -> None:
    bar = _at(TODAY, time(8, 55), "100", "100", "100", "100")
    head, line = dated(LINE, [bar], "GBP", AT)
    assert head == "" and "£100.00 at Mon 21 Dec 08:55 UK, 5 min old." in line
    head, line = dated(LINE, [bar], "GBP", AT + timedelta(seconds=1))
    assert head == "LATE by 6 min, " and line.endswith("6 min old: LATE.")
    assert dated(LINE, [], "GBP", AT)[0] == "PRICE AGE NOT KNOWN, "
    assert "market is shut" in dated(LINE, [bar], "GBP", AT + timedelta(hours=12))[1]
    carried = replace(bar, start=bar.start + timedelta(minutes=4), volume=0)
    assert "last traded Mon 21 Dec 08:55" in dated(LINE, [bar, carried], "GBP", AT)[1]
