"""The 40 day average of On-Balance Volume on SPY: in as it rises, out as it falls."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_volume_balance import VOLUME_BALANCE_BLOCKS

NAME = "kaufman_obv_trend"
Day = tuple[int, int]  #: the close, and the volume in thousands


def _held(days: list[Day]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), c, c, c, c, volume * 1000)
        for n, (c, volume) in enumerate((Decimal(close), volume) for close, volume in days)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_held_while_the_average_of_its_balance_of_volume_rises() -> None:
    """The average moves by today's balance less that of 40 days ago, so day 41 is the first."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    assert row.rule and {row.rule.entry, row.rule.exit} == set(VOLUME_BALANCE_BLOCKS)
    flat, up = [(100, 1)], [(101, 1)]
    held = _held([*flat * 45, *up * 50, *flat * 5])
    assert held == list(range(46, 96)), "kept while the average stands still, out as it falls"
    assert _held([*flat * 45, (101, 2), (100, 1), (100, 9)]) == [46, 47, 48], "1 is left of 2"
    assert _held([*flat * 45, (101, 2), (100, 3), (100, 9)]) == [46], "more sold than bought"
    assert _held([*flat, *up * 41]) == [41, 42], "a rise on day 2 is first read on day 41"
    assert _held(flat * 60) == [], "equal closes add nothing, whatever the volume"
