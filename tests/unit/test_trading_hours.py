"""When a real market could fill an order: a rehearsal must never meet a fill (R-RUNNER-415)."""

from __future__ import annotations

from datetime import UTC, datetime

from desk.trading_hours import trading


def test_an_order_could_fill_in_new_yorks_after_hours_past_midnight_utc() -> None:
    late = datetime(2026, 12, 7, 23, 30, tzinfo=UTC)  # Monday 18:30 in New York: after-hours
    past_midnight = datetime(2026, 12, 8, 0, 30, tzinfo=UTC)  # Monday 19:30 in New York: still
    assert trading(late) == ["New York"]
    assert trading(past_midnight) == ["New York"]  # Monday's session, though UTC reads Tuesday
    assert trading(datetime(2026, 12, 8, 3, 0, tzinfo=UTC)) == []  # 22:00 in New York: shut
