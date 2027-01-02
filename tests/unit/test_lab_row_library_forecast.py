"""Chande's forecast oscillator on SPY: in as its 3 day average crosses over zero, out as it
crosses under."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_crossings import CROSSING_BLOCKS

NAME = "kaufman_residual_cross"


def _held(days: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), close, close, close, close, 1000)
        for n, close in enumerate(map(Decimal, days))
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_as_the_average_gap_from_its_line_crosses_over_zero_and_sold_under() -> None:
    """Five closes make a line and three gaps an average, so day 7 is the first known."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    parts = ["forecast_gap_crosses_over_zero", "forecast_gap_crosses_under_zero"]
    assert set(parts) <= CROSSING_BLOCKS.keys()
    flat, up = [100], [101]
    assert _held([*flat * 20, *up * 10]) == [21, 22, 23], "gaps of 2, 0, -1 and -1 fifths"
    assert _held([*flat * 7, *up * 10]) == [8, 9, 10], "day 7 is known, so day 8 can cross"
    assert _held([*flat * 6, *up * 10]) == [], "over when it is first known is no crossing"
    assert _held([100 + n for n in range(30)]) == [], "closes on a line have no gap"
    swing = [*flat * 7, 80, 150, 110]
    assert _held(swing) == [9], "-40/80, 140/150, -60/110: each over its own close"
