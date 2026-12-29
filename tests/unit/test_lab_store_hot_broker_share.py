"""The store check tells the broker's share of the last session's daily prices."""

from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import audit, bars
from desk.store import Bar
from lab import store_hot

NOW = datetime.combine(date(2026, 11, 17), time(), UTC)
ONE = Decimal(600)


def test_the_store_check_tells_the_brokers_share_of_the_last_session_and_names_the_rest(
    tmp_path: Path,
) -> None:
    """One line the broker priced, one the free archive did: 1 of 2, the second named; once the
    broker prices both, nothing is said."""
    path = tmp_path / bars.LIVE
    days = [Bar(date(2026, 11, d), ONE, ONE + 1, ONE - 1, ONE, 1000) for d in (13, 16)]
    for symbol, source in (("SPY", bars.Source.IBKR), ("QQQ", bars.Source.ARCHIVE)):
        with bars.writing(path, source) as held:
            held.days(audit.line_of("US", symbol), days)
    said, hot = store_hot.report(path, NOW)
    assert hot
    assert "broker gave 1 of 2 daily bars of the last session" in said
    assert "98 in 100 wanted" in said
    assert "not the broker's: QQQ" in said
    with bars.writing(path, bars.Source.IBKR) as held:
        held.days(audit.line_of("US", "QQQ"), days)
    assert "broker gave" not in store_hot.report(path, NOW)[0]
