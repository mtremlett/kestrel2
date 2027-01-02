"""SPY held as its 8 day average less its 18 day one is over that difference's own average."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_ahead_of_crowd import AHEAD_OF_CROWD_BLOCKS

NAME = "kaufman_roc_replication_trenddiff"


def _held(closes: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    high, low = Decimal(105), Decimal(95)
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), Decimal(close), high, low, Decimal(close), 1000)
        for n, close in enumerate(closes)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_held_while_the_difference_is_over_yesterdays_average_of_it() -> None:
    """Closes of 100, then of 101: the difference rises for 8 days and then shrinks."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert AHEAD_OF_CROWD_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    down, up = [100], [101]
    assert _held([*down * 26, *up * 40]) == list(range(27, 38)), "in at the rise, out on day 38"
    assert _held([*down * 25, *up * 40]) == list(range(27, 37)), "nothing is known before day 27"
    assert _held(down * 60) == [], "a difference equal to its average buys nothing"
