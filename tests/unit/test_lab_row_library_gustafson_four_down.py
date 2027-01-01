"""Gustafson's four lower closes (Kaufman, Trading Systems and Methods, 6th ed., chapter 22):
bought after the fourth lower close running; sold after the fifth higher one running, or after
the eighth day past the day it was bought."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_price_persistency import PRICE_PERSISTENCY_BLOCKS

NAME = "kaufman_gustafson_four_down"


def _held(closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), c, c, c, c, 1000)
        for n, c in enumerate(Decimal(str(close)) for close in closes)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_four_lower_closes_buy_and_the_eighth_day_after_the_buy_sells() -> None:
    """The sheet's known answer: bought at day 6's open, so day 14 is the eighth day after, and
    the sale is decided at its close."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row for the sheet"
    assert PRICE_PERSISTENCY_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "with_dividends")
    drift = [96.5, 96.4, 96.6, 96.5, 96.7, 96.6, 96.8, 96.7, 96.9, 96.8]
    assert _held([100, 99, 98, 97, 96, *drift]) == list(range(5, 14))


def test_five_higher_closes_sell_and_an_equal_close_starts_either_count_again() -> None:
    """The book's counts: a close not lower puts the down count to nothing, one not higher the
    up count; and the buy is on the fourth lower close alone, never a later one."""
    fall = [100, 99, 98, 97, 96]
    assert _held([*fall, 97, 98, 99, 100, 101]) == [5, 6, 7, 8, 9]
    assert _held([*fall, 97, 98, 98, 99, 100, 101]) == [5, 6, 7, 8, 9, 10, 11]
    assert _held([100, 99, 98, 98, 97, 96, 95]) == []
    assert _held([100 - n for n in range(16)]) == list(range(5, 14))
