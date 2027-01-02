"""Donchian's four-week rule on SPY, its highs and lows those of the four calendar weeks before."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import card_rows
from lab.block_own_calendar_weeks import CALENDAR_WEEK_BLOCKS

NAME = "kaufman_four_week_rule"
MONDAY = date(2018, 1, 8)


def _held(days: int, told: dict[int, tuple[float, float]], shut: tuple[int, ...] = ()) -> list[int]:
    """The weekdays, the first Monday being 0, after whose closes the row is in: each with a high
    of 50 and a low of 45 but for those told, and no bar on a day New York is shut."""
    opened = [n for n in range(days) if n not in shut]
    bars = []
    for n in opened:
        high, low = (Decimal(str(part)) for part in told.get(n, (50, 45)))
        when, middle = MONDAY + timedelta(n // 5 * 7 + n % 5), (high + low) / 2
        bars.append(Bar(when, middle, high, low, middle, 1000))
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in zip(opened, wants, strict=True) if want]


def test_spy_is_bought_over_four_calendar_weeks_high_and_sold_under_their_low() -> None:
    """Days 0 to 19 are the first four weeks; day 20 is the Monday after them."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill) == (("SPY",), "next_open")
    assert row.warm >= 25, "four weeks and the week begun are 25 sessions, never 4"
    over, under = (50.1, 46), (49, 44.9)
    # the sheet's known answer: a high of 50.1 over 50 buys; a low of 44.9 under 45 sells
    assert _held(25, {20: over, 23: under}) == [20, 21, 22]
    assert _held(25, {}) == []  # a high that only meets the old one
    assert _held(20, {19: over}) == []  # the fourth week is not yet over
    # this week's own low of 40 is no part of the four weeks before it
    assert _held(25, {20: (50.1, 40), 22: (49, 44)}) == [20, 21]
    # the first week's high of 60 counts all the fifth week, and is forgotten in the sixth
    week = {24: (55, 46), 25: (56, 46)}
    assert _held(26, {0: (60, 45), **week}) == [25]
    # a week with a holiday is a week still, where twenty sessions back would reach the 60
    assert _held(26, {4: (60, 45), **week}, shut=(5, 10)) == [25]
    with pytest.raises(ValueError, match="whole number of weeks"):
        CALENDAR_WEEK_BLOCKS["high_over_calendar_weeks"].make(20)  # twenty days are no weeks
