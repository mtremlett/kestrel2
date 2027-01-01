"""Kaufman's turn of the month on the S&P (Trading Systems and Methods, 6th ed., chapter 10):
bought at the close of a month's last session, sold at the close of the next month's third."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

NAME = "kaufman_turn_of_month_sp"


def _wants(first: date, last: date) -> dict[date, float]:
    """The share of SPY wanted after each session's close, flat prices."""
    row = card_rows.one(NAME)
    days = venues.sessions("US", first, last)
    return dict(zip(days, row.decide(np.full((len(days), 1), 100.0), days)[:, 0], strict=True))


def test_spy_is_held_from_the_last_close_of_a_month_to_the_third_of_the_next() -> None:
    """The sheet's known answer, on January's end of 2025: in at that close, out at the third."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row for the sheet"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "same_close", "with_dividends")
    wants = _wants(date(2025, 1, 15), date(2025, 2, 14))
    assert [day for day, share in wants.items() if share] == [
        date(2025, 1, 31),
        date(2025, 2, 3),
        date(2025, 2, 4),
    ]
    assert wants[date(2025, 2, 5)] == 0
