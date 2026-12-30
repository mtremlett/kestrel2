"""The store check counts the free-source days with no trade between two traded days."""

from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import audit, bars
from desk.store import Bar
from lab import store_hot

NOW = datetime.combine(date(2026, 11, 17), time(), UTC)


def _bar(day: int, close: int, volume: int) -> Bar:
    price = Decimal(close)
    return Bar(date(2026, 11, day), price, price + 1, price - 1, price, volume)


def test_the_store_check_counts_and_names_free_days_with_no_trade_between_traded_days(
    tmp_path: Path,
) -> None:
    """A free day with no trade between two traded days is named; the broker's is not, nor is
    one of a pair of untraded days."""
    path = tmp_path / bars.LIVE
    line, pair = audit.line_of("US", "QQQ"), audit.line_of("US", "SPY")
    with bars.writing(path, bars.Source.ARCHIVE) as held:
        held.days(line, [_bar(12, 600, 1000), _bar(13, 603, 0), _bar(16, 601, 1000)])
        held.days(pair, [_bar(11, 500, 9), _bar(12, 500, 0), _bar(13, 500, 0), _bar(16, 500, 9)])
    said, hot = store_hot.report(path, NOW)
    assert "; 1 free-source days with no trade between traded days: QQQ 2026-11-13" in said
    assert hot
    with bars.writing(path, bars.Source.IBKR) as held:
        held.days(line, [_bar(13, 603, 0)])
    assert "no trade between traded days" not in store_hot.report(path, NOW)[0]
