"""trading_hours: when a real market could fill an order (R-RUNNER-415)."""

from datetime import UTC, datetime

from desk.trading_hours import trading


def test_an_order_could_fill_in_new_yorks_after_hours_past_midnight_utc() -> None:
    """New York's after-hours run to 01:00 UTC in winter: past midnight is still the day
    before's session, so a rehearsal there is refused; once they end, nothing trades."""
    assert trading(datetime(2026, 12, 7, 23, 30, tzinfo=UTC)) == ["New York"]
    assert trading(datetime(2026, 12, 8, 0, 30, tzinfo=UTC)) == ["New York"]
    assert trading(datetime(2026, 12, 8, 1, 30, tzinfo=UTC)) == []
