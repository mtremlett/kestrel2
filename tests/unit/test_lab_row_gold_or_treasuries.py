"""g689's page: gold while the S&P 500 fund is up over three months, Treasuries while not."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

ROW, LINES, READS = "g689", ("GLD", "IEF"), ("SPY", "GLD", "IEF")


def _months(changes: list[dict[str, float]]) -> list[str]:
    """The funds held after each month end, all at 100 but for each month's named closes."""
    days = venues.sessions("US", date(2019, 1, 1), date(2021, 12, 31))
    ends = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month]
    closes = np.array([[change.get(fund, 100.0) for fund in READS] for change in changes])
    held = card_rows.one(ROW).decide(closes, tuple(ends[: len(changes)]))
    return [" ".join(fund for fund, share in zip(LINES, day, strict=True) if share) for day in held]


def test_gold_is_held_after_three_rising_months_of_shares_and_treasuries_after_three_falling() -> (
    None
):
    """The page's rule at month ends in our settings, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROW in names, f"page with no row: {ROW}"
    row = card_rows.one(ROW)
    assert (row.lines, row.reads, row.fill) == (LINES, READS, "next_open")
    up, down = {"SPY": 101.0}, {"SPY": 99.0}
    assert _months([{}, {}, up, up, down]) == ["", "", "", "GLD", "IEF"]
    assert _months([{}, {}, {}, {}, up])[3:] == ["IEF", "GLD"]
    assert _months([{"SPY": 102.0}, {}, {}, up, up])[3:] == ["IEF", "GLD"]
    assert _months([{}, {}, {}, {"SPY": 101.0, "GLD": 50.0, "IEF": 150.0}])[3:] == ["GLD"]
