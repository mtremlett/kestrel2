"""Bollinger's band on SPY: in at a close over the upper band, out at one under its centre line."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_over_band import OVER_BAND_BLOCKS

NAME = "kaufman_bollinger_break"


def _held(closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), c, c, c, c, 1000)
        for n, c in enumerate(Decimal(str(close)) for close in closes)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_over_the_upper_band_and_sold_under_the_centre_line() -> None:
    """Closes of 99 and 101 by turns, then one more; the 20 days always count today."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert OVER_BAND_BLOCKS.items() <= blocks.BLOCKS.items(), "the buy never joined the list"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "with_dividends")
    turns = [99.0, 101.0] * 10
    assert _held([*turns, 102.3]) == [], "the average is 100.165, the deviation 1.090: band 102.34"
    assert _held([*turns, 102.5]) == [21], "the average is 100.175, the deviation 1.110: 102.39"
    assert _held([*turns[2:], 103]) == [], "only 19 days are known"
    assert _held([*turns[1:], 103]) == [20], "and now 20 are"
    assert _held([100.0] * 25) == [], "closes that never move have no band to break"
    # After 103 the centre line is 100.16 at the next close, and 100.215 at the one after it.
    assert _held([*turns, 103, 100.2, 100.1]) == [21, 22], "held inside the band, sold under it"
