"""earnings_history: past quarters, asked by the evening collection, known from the next day."""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk import collector, earnings_history


def _body(*rows: tuple[str, str, str, str]) -> bytes:
    keys = ("fiscalDateEnding", "reportedDate", "reportedEPS", "estimatedEPS")
    told = [dict(zip(keys, row, strict=True)) for row in rows]
    return json.dumps({"quarterlyEarnings": told}).encode()


def test_the_evening_collection_asks_past_earnings_and_a_quarter_is_known_the_day_after_it_was_told() -> (  # noqa: E501 the card names it
    None
):
    (source,) = [s for s in collector.SOURCES if s.read.__module__ == "desk.earnings_history"]
    body = _body(
        ("2024-03-31", "2024-04-24", "1.68", "1.60"),
        ("2023-12-31", "2024-01-24", "-3.87", "None"),
    )
    quarters = earnings_history.read("IBM", body)
    assert [q.ended for q in quarters] == [date(2023, 12, 31), date(2024, 3, 31)]
    assert quarters[0].forecast is None and quarters[1].earnings == Decimal("1.68")
    assert earnings_history.known(quarters, date(2024, 4, 24)) == quarters[:1]
    assert earnings_history.known(quarters, date(2024, 4, 25)) == quarters
    for told, earnings in (("2024-03-01", "1.68"), ("2024-04-24", "None")):
        with pytest.raises(ValueError, match="IBM.*2024-03-31"):
            earnings_history.read("IBM", _body(("2024-03-31", told, earnings, "1.60")))
    # one company an evening, weekdays only, and in seven evenings every company has its turn
    evenings = [date(2026, 12, 21) + timedelta(days=n) for n in (0, 1, 2, 3, 4, 7, 8)]
    asked = [symbol for day in evenings for symbol, _ in source.asks("k", day)]
    assert sorted(asked) == sorted("AAPL TSLA NVDA SPCX MSTR AMD MU".split())
    assert source.kind != collector.EARNINGS  # a past day is never read as one announced
