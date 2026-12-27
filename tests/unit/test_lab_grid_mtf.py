"""His hourly pairing: a daily buy rule read from yesterday, an hourly sell rule (RB-830)."""

from __future__ import annotations

from datetime import UTC, date, datetime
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
