"""T2-21's page: the S&P 500 fund held while its month ends over the mean of ten month ends."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

ROW = "T2-21"


def _held(closes: list[float]) -> list[int]:
    """The month ends, the first being 1, after which the row holds its one fund whole."""
    days = venues.sessions("US", date(2019, 1, 1), date(2021, 12, 31))
    ends = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month]
    grid = np.array(closes, dtype=np.float64)[:, None]
    wants = card_rows.one(ROW).decide(grid, tuple(ends[: len(closes)]))[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    return [n for n, share in enumerate(wants, 1) if share]


def test_spy_is_held_whole_while_a_month_ends_over_the_mean_of_its_last_ten() -> None:
    """The page's own test, then its near misses: a tie keeps what was held, nine month ends hold
    nothing, and the month just ended is one of the ten."""
    assert ROW in {path.stem for path in card_rows.CARDS.glob("*.toml")}, f"no row: {ROW}"
    row = card_rows.one(ROW)
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "next_open")
    assert row.says["prices"] == "as_traded", "the page's signal reads the price alone"
    flat: list[float] = [100] * 10
    assert _held([*flat, 105, 108, 110, 107, 104, 101]) == [11, 12, 13, 14, 15]
    assert _held([*flat, 100, 100]) == [], "level with its mean from the start: never bought"
    assert _held([*[100] * 8, 110]) == [], "nine month ends make no mean of ten"
    assert _held([*[100] * 8, 110, 145, 90]) == [10], "in at the tenth, out under its mean"
    assert _held([90, *[100] * 12]) == [10, 11, 12, 13], "level while held, it is kept"
