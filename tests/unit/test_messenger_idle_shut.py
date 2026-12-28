"""The desk is told as not trading only once a market has been open long enough to trade."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import book, messenger
from desk.broker import Fill


def test_on_a_day_london_is_shut_not_trading_is_told_from_new_yorks_hours(tmp_path: Path) -> None:
    """Mon 28 Dec 2026: London shut, New York from 14:30 UK. An hour and a half after the day's
    first open is the same wait as London's 08:00 and 09:30."""
    sent: list[str] = []

    def post(words: str) -> int:
        sent.append(words)
        return len(sent)

    def at(hour: int, minute: int) -> datetime:
        return datetime(2026, 12, 28, hour, minute, tzinfo=UTC)

    for hour, minute in ((9, 33), (14, 29), (15, 59)):
        messenger.idle(tmp_path, at(hour, minute), post)
        assert sent == [], f"{hour:02}:{minute:02} UK, no market open 90 minutes: {sent}"
    told = messenger.idle(tmp_path, at(16, 0), post)
    assert told and "not trading" in told.text and "16:00 UK" in told.text, told
    assert messenger.idle(tmp_path, at(17, 0), post) == told and len(sent) == 1
    fill = Fill("X1", "o", "AAPL", 2, Decimal(80), date(2026, 12, 28))
    traded = tmp_path / "traded"
    traded.mkdir()
    book._record(traded, [fill])
    assert messenger.idle(traded, at(16, 0), post) is None
    london = datetime(2026, 11, 16, 9, 30, tzinfo=UTC)
    usual = messenger.idle(tmp_path, london, post)
    assert usual and usual.text == messenger.NOT_TRADING, "a day London trades is as before"
