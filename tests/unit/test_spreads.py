"""Contract tests of desk/spreads.py: a line's half spread measured from its minute quotes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from desk import spreads


def test_a_lines_half_spread_is_measured_at_the_open_the_close_and_the_whole_day() -> None:
    start = datetime(2026, 12, 14, 8, 0, tzinfo=UTC)  # London's continuous trading, 08:00-16:30
    quotes = []
    for n in range(510):
        if n < 30:
            bid, ask = ("99.6", "100.4") if n % 5 == 0 else ("99.8", "100.2")
        elif n >= 480:
            bid, ask = "99.97", "100.03"
        else:
            bid, ask = "99.95", "100.05"
        quotes.append((start + timedelta(minutes=n), Decimal(bid), Decimal(ask)))
    got = spreads.measure("ISF", "LSE", quotes)
    assert got == {
        "open": (Decimal("0.2"), Decimal("0.4")),
        "close": (Decimal("0.03"), Decimal("0.03")),
        "day": (Decimal("0.05"), Decimal("0.05")),
    }
    crossed = [*quotes[:5], (start + timedelta(minutes=5), Decimal("100.1"), Decimal("100.0"))]
    with pytest.raises(ValueError, match=r"ISF.*08:05"):
        spreads.measure("ISF", "LSE", crossed)
    with pytest.raises(ValueError, match=r"ISF.*close"):
        spreads.measure("ISF", "LSE", quotes[:100])
