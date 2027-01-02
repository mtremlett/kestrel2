"""Ehlers' Relative Vigor Index on QQQ: in as it crosses over its signal, out as it crosses
under."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_crossings import CROSSING_BLOCKS

NAME = "kaufman_rvi_signal_cross"
Day = tuple[int, int]  #: the body, and the high less the low; every day closes at 100


def _held(days: list[Day]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    close = Decimal(100)
    bars = []
    for n, (body, span) in enumerate(days):
        low = min(close, close - body)
        when = date(2018, 1, 1) + timedelta(n)
        bars.append(Bar(when, close - body, low + span, low, close, 1000))
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_qqq_is_bought_as_vigor_crosses_over_its_signal_and_sold_as_it_crosses_under() -> None:
    """Thirteen days make the first reading and sixteen the first signal."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    parts = ["vigor_crosses_over_signal", "vigor_crosses_under_signal"]
    assert set(parts) <= CROSSING_BLOCKS.keys()
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("QQQ",), "next_open", "as_traded")
    down, up = [(-1, 4)], [(1, 4)]
    held = _held([*down * 16, *up * 20, *down * 2])
    assert held == list(range(17, 37)), "in at the first rise, kept while equal, out at the fall"
    assert _held(down * 30) == [], "two that are equal have not crossed"
    assert _held([*down * 15, *up * 3]) == [], "over when both are first known is no crossing"
    assert _held([*up * 16, *[(1, 2)] * 3]) == [17, 18, 19], "the same body in a narrower day"
    assert _held([*up * 16, *[(1, 8)] * 3]) == [], "the same body in a wider day"
    assert _held([(0, 0)] * 30) == [], "days with no range at all give no reading"
    mixed = [*down * 16, (0, 4), (-2, 4), (-2, 4), (2, 4)]
    assert _held(mixed) == [17, 18], "the middle two of four days count double, in both"
