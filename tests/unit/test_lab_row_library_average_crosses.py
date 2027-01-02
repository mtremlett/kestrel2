"""Kaufman's two crossings of plain averages on SPY: 50 over 200 days, and 30 over 100."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_average_cross import AVERAGE_CROSS_BLOCKS


def _held(name: str, closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), c, c, c, c, 1000)
        for n, c in enumerate(Decimal(str(close)) for close in closes)
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


@pytest.mark.parametrize(
    ("name", "short", "long"),
    [("kaufman_golden_cross", 50, 200), ("kaufman_two_ma_cross", 30, 100)],
)
def test_spy_is_bought_as_the_short_average_crosses_over_the_long_and_sold_as_it_crosses_under(
    name: str, short: int, long: int
) -> None:
    """Flat at 100, one odd day tells when each average takes it in and lets it go."""
    assert name in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert AVERAGE_CROSS_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined"
    row = card_rows.one(name)
    assert (row.lines, row.fill) == (("SPY",), "next_open")
    flat = [100.0]
    # a day of 200 lifts the short average over at once, and under as it leaves the short one
    up = [*flat * long, 200, *flat * (short + 5)]
    assert _held(name, up) == list(range(long + 1, long + short + 1))
    # a day of 50: over as it leaves the short average; once it leaves the long one too the two
    # are equal, which is no crossing, and the last day's 99 is
    down = [*flat * long, 50, *flat * (long + 2), 99]
    assert _held(name, down) == list(range(long + short + 1, 2 * long + 4))
    # already over when both are first known: no crossing, so nothing is bought
    assert _held(name, [*flat * (long - 1), 200, 200, 200]) == []
