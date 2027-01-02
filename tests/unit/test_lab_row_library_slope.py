"""SPY held while the straight line through its last 60 closes slopes up, sold as it slopes down."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_slope import SLOPE_BLOCKS

NAME = "kaufman_linreg_slope"


def _held(closes: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    bars = []
    for n, whole in enumerate(closes):
        close = Decimal(whole)
        bars.append(Bar(date(2018, 1, 1) + timedelta(n), close, close + 1, close - 1, close, 1000))
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_held_while_the_line_through_sixty_closes_slopes_up_and_sold_when_down() -> None:
    """One higher close among level ones tips the line up while it is in the later half of the
    sixty days, and down once it is in the earlier half."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert list(SLOPE_BLOCKS) == ["line_slopes_up", "line_slopes_down"]
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    flat = [100]
    held = _held([*flat * 60, 101, *flat * 70])
    assert held == list(range(61, 91)), "thirty days in the later half, then out"
    assert _held([*flat * 59, 101]) == [60], "sixty closes are enough"
    assert _held([*flat * 58, 101]) == [], "fifty-nine are not"
    assert _held([*flat * 60, 99, *flat * 29]) == [], "a lower close tips it down"
    assert _held([*flat * 60, 99, *flat * 30]) == [91], "and up from the earlier half"
    assert _held(flat * 130) == [], "a level line buys nothing"
