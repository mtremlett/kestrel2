"""g2531's page: emerging shares against American ones over twelve months."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

ROW, LINES = "g2531", ("SPY", "EEM")


def _months(changes: list[dict[str, float]]) -> list[str]:
    """The fund held after each month end, all at 100 but for each month's named closes."""
    days = venues.sessions("US", date(2019, 1, 1), date(2021, 12, 31))
    ends = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month]
    closes = np.array([[change.get(fund, 100.0) for fund in LINES] for change in changes])
    held = card_rows.one(ROW).decide(closes, tuple(ends[: len(changes)]))
    return [" ".join(fund for fund, share in zip(LINES, day, strict=True) if share) for day in held]


def test_the_share_market_that_led_over_twelve_months_is_held_alone() -> None:
    """The leader over twelve months is held alone, and nothing before twelve are known."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROW in names, f"page with no row: {ROW}"
    row = card_rows.one(ROW)
    assert (row.lines, row.reads, row.fill) == (LINES, LINES, "next_open")
    flat: list[dict[str, float]] = [{} for _ in range(12)]
    both_fell = {"SPY": 95.0, "EEM": 90.0}
    assert _months([*flat, {"SPY": 104.0, "EEM": 107.0}]) == [*[""] * 12, "EEM"]
    assert _months([*flat, {"EEM": 107.0}, both_fell])[12:] == ["EEM", "SPY"]
    old = [{"SPY": 90.0}, *flat[1:]]
    assert _months([*old, {"EEM": 105.0}, {"EEM": 105.0}])[12:] == ["SPY", "EEM"]
