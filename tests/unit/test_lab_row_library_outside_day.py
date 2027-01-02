"""Arnold's outside day on SPY: in at its close over the day before's high, out three closes on."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_outside_close import OUTSIDE_CLOSE_BLOCKS

NAME = "kaufman_outside_day_close"
Day = tuple[float, float, float]  #: a day's high, low and close

BEFORE, OUTSIDE, QUIET = (11, 10, 10.5), (12, 9.5, 11.5), (11.9, 11, 11.5)


def _held(*days: Day) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = []
    for n, day in enumerate(days):
        high, low, close = (Decimal(str(part)) for part in day)
        when = date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5)
        bars.append(Bar(when, close, high, low, close, 1000))
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_on_an_outside_day_closing_over_the_old_high_and_sold_three_days_on() -> None:
    """The sheet's known answer: a day of 12 and 9.5 closing at 11.5 after one of 11 and 10."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert list(OUTSIDE_CLOSE_BLOCKS) == ["outside_day_close_over_high", "days_held"]
    row = card_rows.one(NAME)
    assert (row.lines, row.fill) == (("SPY",), "same_close")
    assert _held(BEFORE, OUTSIDE, QUIET, QUIET, QUIET, QUIET) == [2, 3, 4]
    assert _held(BEFORE, (12, 9.5, 11), QUIET) == []  # a close on the old high
    assert _held(BEFORE, (12, 10, 11.5), QUIET) == []  # a low that only meets the old one
    assert _held(BEFORE, (11, 9.5, 11), QUIET) == []  # a high that only meets the old one
    # the stop: a close under the outside day's low sells; one on it, after a dip under, does not
    assert _held(BEFORE, OUTSIDE, (11, 9, 9.4), QUIET) == [2]
    assert _held(BEFORE, OUTSIDE, (11, 9, 9.5), QUIET, QUIET) == [2, 3, 4]
    # a second outside day inside the trade does not lengthen it
    assert _held(BEFORE, OUTSIDE, (12.5, 9.4, 12.2), QUIET, QUIET, QUIET) == [2, 3, 4]
