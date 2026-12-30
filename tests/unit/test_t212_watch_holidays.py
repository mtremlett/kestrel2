"""A holding's bars are old when its market has traded since, not when a holiday has passed."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from desk import t212_readings
from desk.lines import Line
from desk.store import Bar

LINE = Line("TST", "LSE", "GBP", 1, isin="GB00BH4HKS39")
HELD: Any = SimpleNamespace(isin=LINE.isin, ticker="TST", unit="GBP")


def _flat(day: date, price: Decimal) -> Bar:
    """A made-up day that never moved."""
    return Bar(day, price, price, price, price, 1000)


def _unread(newest: date, at: datetime) -> bool:
    """Whether the look at `at` says the line's figures are not read for their age."""
    days = [date.fromordinal(newest.toordinal() - n) for n in range(59, -1, -1)]
    bars: Sequence[Bar] = [_flat(d, Decimal(100 + n % 2)) for n, d in enumerate(days)]
    said = t212_readings.crossings(HELD, Decimal(100), LINE, lambda _line, _span: bars, at)
    return any("the newest bar is of" in words for words in said.values())


def test_bars_are_called_old_only_when_the_market_has_traded_two_sessions_since() -> None:
    """London shut from the 24th of December to the 29th: one half session after the 23rd is no
    fault to wake him for. Two sessions gone and over four days old is, as on any other week."""
    eve_missed = date(2026, 12, 23)
    assert not _unread(eve_missed, datetime(2026, 12, 28, 0, 2, tzinfo=UTC))
    assert not _unread(eve_missed, datetime(2026, 12, 29, 9, tzinfo=UTC)), "its session is not over"
    assert _unread(eve_missed, datetime(2026, 12, 29, 18, tzinfo=UTC))
    assert _unread(date(2026, 11, 9), datetime(2026, 11, 16, 9, tzinfo=UTC)), "a plain week"
    assert not _unread(date(2026, 11, 12), datetime(2026, 11, 16, 9, tzinfo=UTC))
