"""His forty-two hourly pairings tried on a line's hourly bars, after costs (RB-830)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from desk.spans import Timed
from lab import grid_mtf


def _session(day: date, close: float) -> list[Timed]:
    """Four hourly bars of one US session, each at the day's close."""
    c = Decimal(str(close))
    return [
        Timed("1h", datetime(day.year, day.month, day.day, h, tzinfo=UTC), c, c, c, c, 1)
        for h in (15, 16, 17, 18)
    ]


def _line(closes: list[float]) -> tuple[list[Timed], list[date]]:
    """The hourly bars and days of a line closing at these prices, a day each."""
    first = date(2026, 1, 5)
    days = [first + timedelta(days=i) for i in range(len(closes))]
    return [bar for d, c in zip(days, closes, strict=True) for bar in _session(d, c)], days


def test_every_hourly_pairing_is_tried_after_costs_and_reads_only_yesterdays_daily_close() -> None:
    """All 42 come back; a rising line is bought and pays its costs; a flat one is never bought;
    the last day's daily close moves nothing its hours did."""
    from lab import grid_mtf_search

    rising = [100.0 + i for i in range(60)]
    hours, days = _line(rising)
    rows = grid_mtf_search.search(hours, days, rising)
    assert set(rows) == set(grid_mtf.PAIRS)
    first = rows[("over_daily_9", "under_hourly_21")]
    assert first.trades >= 1
    assert 0 < first.gain < first.gross
    flat_hours, flat_days = _line([100.0] * 60)
    flat = grid_mtf_search.search(flat_hours, flat_days, [100.0] * 60)
    assert all(row.trades == 0 and row.gain == 0 for row in flat.values())
    moved = grid_mtf_search.search(hours, days, [*rising[:-1], 1.0])
    assert moved == rows
    flat_then_spike = grid_mtf_search.search(flat_hours, flat_days, [*[100.0] * 59, 200.0])
    assert flat_then_spike[("over_daily_9", "under_hourly_21")].trades == 0
