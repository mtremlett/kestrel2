"""Chande and Kroll's body momentum on SPY: in over 70, out under 20."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_candle_bodies import CANDLE_BODIES_BLOCKS

NAME = "kaufman_candle_body_momentum"


def _held(days: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in: every day closes at 100, its
    body the close less the open."""
    high, low, close = Decimal(106), Decimal(94), Decimal(100)
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), close - body, high, low, close, 1000)
        for n, body in enumerate(days)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_as_body_momentum_crosses_over_seventy_and_sold_under_twenty() -> None:
    """Fourteen falling bodies of 1 stand first, so the measure begins at 0."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    parts = ["body_momentum_crosses_over", "body_momentum_under"]
    assert list(CANDLE_BODIES_BLOCKS) == parts
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    down, up, none = [-1], [1], [0]
    held = _held([*down * 14, *up * 20, *down * 14])
    assert held == list(range(24, 46)), "in with 10 of 14 up, out with 12 of 14 down"
    assert _held([*down * 14, *[5] * 6]) == [19, 20], "sizes are added, days are not counted"
    at_seventy = [*none * 4, *down * 3, *up * 7]
    assert _held([*at_seventy, *none, *up]) == [16], "70 is not over 70; 8 parts of 11 are"
    at_twenty = [*down * 14, *up * 20, *down * 8, *none * 4]
    assert _held([*at_twenty, *none]) == list(range(24, 47)), "20 is not under 20; 1 of 9 is"
    assert _held(up * 20) == [], "over when it is first known is no crossing"
    assert _held(none * 20) == [], "no bodies at all give no reading"
    gap = [*none * 14, *up]
    assert _held([*up * 14, *gap]) == [], "no reading leaves the last one, over, standing"
    assert _held([*down * 14, *gap]) == [29], "or not over: it is not forgotten"
