"""Woodshedder's rule on SPY: in as the 5 day change is under the 252 day one for two days."""

import tomllib
from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_woodshedder import WOODSHEDDER_BLOCKS

NAME = "kaufman_woodshedder_roc"


def _held(closes: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    high, low = Decimal(105), Decimal(95)
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), Decimal(close), high, low, Decimal(close), 1000)
        for n, close in enumerate(closes)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_when_its_week_lags_its_year_two_days_and_sold_on_the_mirror() -> None:
    """The week's change is under the year's when the close 5 days ago is over that of 252 ago."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    says = tomllib.loads((card_rows.CARDS / f"{NAME}.toml").read_text(encoding="utf-8"))
    assert {says["entry"], says["exit"]} == set(WOODSHEDDER_BLOCKS), "its own two parts"
    flat = [100]
    assert _held([*flat * 250, 101, 101, *[99] * 9]) == [257, 258], "two days to buy, two to sell"
    assert _held([*flat * 250, 101, *flat * 9]) == [], "one day alone buys nothing"
    assert _held([99, 99, *flat * 270]) == list(range(254, 273)), "known on 253, kept while equal"
    assert _held([99, *flat * 270]) == [], "day 253 alone is one day"
