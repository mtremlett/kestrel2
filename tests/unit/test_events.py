"""The one events calendar: a line's day named as it was known at a moment (BIC-06, Q8)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from desk import collector, events
from desk.lines import LINES

NVDA = next(line for line in LINES if line.symbol == "NVDA")
TOLD = datetime(2026, 12, 1, 22, 15, tzinfo=UTC)  #: the evening Finnhub told NVDA's date
FOMC = date(2026, 12, 9)  #: the Fed's December decision, and NVDA's planted earnings day


def _ask(address: str) -> bytes:
    rows = [{"date": FOMC.isoformat(), "symbol": "NVDA"}] if "calendar" in address else []
    return json.dumps({"earningsCalendar": rows} if rows else []).encode()


def test_a_day_with_earnings_and_a_bank_decision_names_both_as_known_then(tmp_path: Path) -> None:
    assert collector.run(tmp_path, {"FINNHUB_API_KEY": "k"}, TOLD, _ask) == 0
    assert events.ahead(tmp_path, NVDA, FOMC, TOLD) == ("FOMC", "earnings")
    before = TOLD - timedelta(seconds=1)  # the date was not yet told: the decision alone
    assert events.ahead(tmp_path, NVDA, FOMC, before) == ("FOMC",)
    assert events.ahead(tmp_path, NVDA, date(2026, 12, 8), TOLD) == ()  # a plain day
    with pytest.raises(ValueError, match="no events for venue 'US' in 2028"):
        events.ahead(tmp_path, NVDA, date(2028, 1, 6), TOLD)  # no calendar: never an empty answer
