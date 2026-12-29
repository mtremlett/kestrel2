"""His hourly pairs under each of his three stops (RB-611)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from desk.spans import Timed
from lab import grid_mtf, grid_mtf_search
from lab.presets import STOP_BLOCKS


def _hours(closes: list[float] | list[Decimal]) -> tuple[list[Timed], list[date]]:
    days = [date(2024, 1, 1) + timedelta(days=i) for i in range(len(closes))]
    hours = [
        Timed("1h", datetime(d.year, d.month, d.day, h, tzinfo=UTC), c, c, c, c, 1)
        for d, c in zip(days, (Decimal(str(x)) for x in closes), strict=True)
        for h in (15, 16, 17, 18)
    ]
    return hours, days


def test_each_hourly_pair_is_tried_under_each_of_his_three_stops_and_a_stop_sells_in_a_fall() -> (
    None
):
    """Sixty days rising, twenty falling hard: the pair that never sells is stopped out."""
    closes = [100.0 + i for i in range(60)] + [159.0 - 5 * (i + 1) for i in range(20)]
    hours, days = _hours(closes)
    found = grid_mtf_search.search(hours, days, closes)
    stops = [stop.value for stop in STOP_BLOCKS]
    assert found.tried == 3 * len(grid_mtf.PAIRS)
    assert sorted((row.pair, row.stop) for row in found.rows) == sorted(
        (pair, stop) for pair in grid_mtf.PAIRS for stop in stops
    )
    weak = ("strength_under_30", "strength_over_75")
    fixed = next(r for r in found.rows if r.pair == weak and r.stop == stops[0])
    bought, sold = fixed.trades[0][:2]
    assert bought == 245
    assert sold is not None and sold < len(hours) - 1


def test_a_stop_that_cannot_be_called_is_said_and_never_told_as_no_trade() -> None:
    """Prices too long for floating point: each try is counted, its row says why it has none."""
    closes = [100.0 + i for i in range(80)]
    long = Decimal("100.1234567890123456789012345")
    hours, days = _hours([long + i for i in range(80)])
    found = grid_mtf_search.search(hours, days, closes)
    assert found.tried == 3 * len(grid_mtf.PAIRS)
    assert all(row.refused and row.gain is None and row.later is None for row in found.rows)
    said = grid_mtf_search._best_said(found, hours)
    assert f"{found.tried} tries could not be called" in said, said
