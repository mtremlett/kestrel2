"""A daily rule on hourly bars reads yesterday's daily figure only (RB-830, fault 4)."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from desk.spans import Timed
from lab import grid_daily_rule


def _hours(day: date) -> list[Timed]:
    """Four hourly bars of one US session, in UTC."""
    one = Decimal(1)
    return [
        Timed("1h", datetime(day.year, day.month, day.day, h, tzinfo=UTC), one, one, one, one, 1)
        for h in (15, 16, 17, 18)
    ]


def test_each_hour_is_shown_the_daily_figure_of_the_trading_day_before_its_own() -> None:
    """Friday's hours see Thursday's figure, Monday's see Friday's, Thursday's see none."""
    days = [date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 7)]
    hours = [bar for day in days for bar in _hours(day)]
    shown = grid_daily_rule.yesterdays(hours, days, [10.0, 20.0, 30.0])
    assert len(shown) == 12
    assert all(math.isnan(v) for v in shown[:4])
    assert list(shown[4:8]) == [10.0] * 4
    assert list(shown[8:]) == [20.0] * 4
    moved = grid_daily_rule.yesterdays(hours, days, [10.0, 20.0, 99.0])
    assert list(moved[4:]) == list(shown[4:])


def test_a_daily_list_out_of_step_or_order_is_refused_by_name() -> None:
    """Mismatched lengths and unordered days are errors, never a quiet guess."""
    hours = _hours(date(2026, 12, 4))
    with pytest.raises(ValueError, match="2 days but 1"):
        grid_daily_rule.yesterdays(hours, [date(2026, 12, 3), date(2026, 12, 4)], [1.0])
    with pytest.raises(ValueError, match="oldest first"):
        grid_daily_rule.yesterdays(hours, [date(2026, 12, 4), date(2026, 12, 3)], [1.0, 2.0])
