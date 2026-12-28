"""X37's page: shares while the ten-year Treasury beats the thirty-year one, else the bond."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

ROW, LINES, READS = "X37", ("SPY", "TLT"), ("IEF", "TLT")


def _months(changes: list[dict[str, float]]) -> list[str]:
    """The funds held after each month end, all at 100 but for each month's named closes."""
    days = venues.sessions("US", date(2019, 1, 1), date(2021, 12, 31))
    ends = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month]
    closes = np.array([[change.get(fund, 100.0) for fund in READS] for change in changes])
    held = card_rows.one(ROW).decide(closes, tuple(ends[: len(changes)]))
    return [" ".join(fund for fund, share in zip(LINES, day, strict=True) if share) for day in held]


def test_shares_are_held_while_the_ten_year_bond_beats_the_thirty_year_one() -> None:
    """The page's rule at month ends in our settings, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROW in names, f"page with no row: {ROW}"
    row = card_rows.one(ROW)
    assert (row.lines, row.reads, row.fill) == (LINES, READS, "next_open")
    ten = {"IEF": 101.0}
    assert _months([{}, ten]) == ["", "SPY"]
    assert _months([{}, ten, {"IEF": 101.0, "TLT": 102.0}]) == ["", "SPY", "TLT"]
    assert _months([{}, {"IEF": 98.0, "TLT": 97.0}, {"IEF": 95.0, "TLT": 95.0}])[1:] == [
        "SPY",
        "TLT",
    ]
    assert _months([{}, {}, ten, ten])[1:] == ["TLT", "SPY", "TLT"]
