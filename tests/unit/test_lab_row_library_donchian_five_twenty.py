"""Donchian's 5 and 20 day averages with a day's range about them, on SPY and on GLD."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_donchian_averages import DONCHIAN_AVERAGE_BLOCKS

ROWS = {"kaufman_donchian_5_20-SPY": "SPY", "kaufman_donchian_5_20-GLD": "GLD"}


def _held(name: str, closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; each day opens at its close,
    its high 1 over that and its low 1 under."""
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), c, c + 1, c - 1, c, 1000)
        for n, c in enumerate(Decimal(str(close)) for close in closes)
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_bought_a_range_over_both_averages_and_sold_a_range_under_either() -> None:
    """Twenty days at 100: both averages 100, the average true range 2, all as at the day before."""
    assert DONCHIAN_AVERAGE_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined"
    for name, line in ROWS.items():
        assert (card_rows.CARDS / f"{name}.toml").exists(), f"no row of the sheet on {line}"
        row = card_rows.one(name)
        assert (row.lines, row.fill, row.says["prices"]) == ((line,), "next_open", "as_traded")
        flat = [100.0] * 20
        assert _held(name, [*flat, 102, 102]) == [], "a close that only meets the line"
        assert _held(name, [*flat[1:], 102.01]) == [], "only 19 days stand before it"
        # Day 21 makes the averages 100.402 and 100.1005 and the range 2.0505 (its own is 3.01):
        # the lines under them are 98.3515 and 98.05.
        assert _held(name, [*flat, 102.01, 98.36]) == [21, 22]
        assert _held(name, [*flat, 102.01, 98.34]) == [21], "under the 5 day line alone is enough"
        # Fifteen days at 100, then five at 90, the first of them ranging 11: the averages are 90
        # and 97.5, the range 2.45, the lines over them 92.45 and 99.95.
        fell = [*[100.0] * 15, *[90.0] * 5]
        assert _held(name, [*fell, 99.94]) == [], "over the 5 day line alone is not enough"
        assert _held(name, [*fell, 99.96]) == [21], "over both"
