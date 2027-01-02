"""Chande's Qstick on SPY: in as the average body crosses over its own average, out as it crosses
under."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_crossings import CROSSING_BLOCKS

NAME = "kaufman_qstick_cross"


def _held(bodies: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in: every day closes at 100, and
    its body is the close less the open."""
    high, low, close = Decimal(105), Decimal(95), Decimal(100)
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), close - body, high, low, close, 1000)
        for n, body in enumerate(bodies)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_as_qstick_crosses_over_its_average_and_sold_as_it_crosses_under() -> None:
    """Falling bodies of 1, then rising ones: eight days in Qstick and eight in its average."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    parts = ["qstick_crosses_over_average", "qstick_crosses_under_average"]
    assert set(parts) <= CROSSING_BLOCKS.keys()
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    down, up = [-1], [1]
    held = _held([*down * 16, *up * 20, *down * 2])
    assert held == list(range(17, 37)), "in at the first rise, kept while equal, out at the fall"
    assert _held(down * 20) == [], "two that are equal have not crossed"
    assert _held([*down * 15, *up * 3]) == [16, 17, 18], "both are first known on day 15"
    assert _held([*down * 14, *up * 3]) == [], "over when both are first known is no crossing"
