"""His hourly pairing: a daily buy rule read from yesterday, an hourly sell rule (RB-830)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import numpy as np
import pytest

from desk.spans import Timed
from lab import grid_mtf


def _hours(day: date) -> list[Timed]:
    """Four hourly bars of one US session, in UTC."""
    one = Decimal(1)
    return [
        Timed("1h", datetime(day.year, day.month, day.day, h, tzinfo=UTC), one, one, one, one, 1)
        for h in (15, 16, 17, 18)
    ]


def test_the_pairing_buys_on_yesterdays_daily_turn_and_sells_on_the_hourly_rule() -> None:
    """Tuesday's turn to buy is acted on Wednesday; the Wednesday sell holds to the end."""
    days = [date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9), date(2026, 12, 10)]
    hours = [bar for day in days for bar in _hours(day)]
    sell = np.zeros(16, dtype=np.bool_)
    sell[10] = True
    expected = [False] * 8 + [True, True] + [False] * 6
    held = grid_mtf.held(hours, days, [False, True, True, True], sell)
    assert [bool(v) for v in held] == expected
    flipped = grid_mtf.held(hours, days, [False, True, False, True], sell)
    assert [bool(v) for v in flipped] == expected
    with pytest.raises(ValueError, match="16 hours but 15"):
        grid_mtf.held(hours, days, [False, True, True, True], sell[:15])


def _session(day: date, close: float) -> list[Timed]:
    """Four hourly bars of one session, each at the day's close."""
    c = Decimal(str(close))
    return [
        Timed("1h", datetime(day.year, day.month, day.day, h, tzinfo=UTC), c, c, c, c, 1)
        for h in (15, 16, 17, 18)
    ]


def test_the_forty_two_hourly_pairs_read_only_yesterdays_daily_figures() -> None:
    """Seven buys by six sells; the first day buys nothing, a rising line is bought on its last
    day and not sold, and altering the last day's daily close changes no answer."""
    first = date(2026, 1, 5)
    days = [first + timedelta(days=i) for i in range(60)]
    closes = [100.0 + i for i in range(60)]
    hours = [bar for day, close in zip(days, closes, strict=True) for bar in _session(day, close)]
    buys = {b for b, _ in grid_mtf.PAIRS}
    sells = {s for _, s in grid_mtf.PAIRS}
    assert (len(grid_mtf.PAIRS), len(set(grid_mtf.PAIRS)), len(buys), len(sells)) == (42, 42, 7, 6)
    shown = grid_mtf.signals(hours, days, closes)
    assert set(shown) == set(grid_mtf.PAIRS)
    entry, exit_ = shown[("over_daily_9", "under_hourly_21")]
    assert len(entry) == len(exit_) == len(hours)
    assert not entry[:4].any()
    assert entry[-4:].all()
    assert not exit_[-4:].any()
    moved = grid_mtf.signals(hours, days, [*closes[:-1], 1.0])
    for pair in grid_mtf.PAIRS:
        assert list(moved[pair][0]) == list(shown[pair][0]), pair
        assert list(moved[pair][1]) == list(shown[pair][1]), pair
