"""Free questions: a notice of a limit is owed and asked first on the next evening."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

import pytest

from desk import collector

MONDAY = datetime(2026, 11, 16, 22, 15, tzinfo=UTC)
NOTICE = {"Information": "Our standard API rate limit is 25 requests per day."}
PRICES = "TIME_SERIES"


def test_a_notice_in_place_of_data_is_owed_and_asked_first_the_next_evening(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {"ALPHAVANTAGE_API_KEY": "hidden123"}
    asked: list[str] = []

    def notice(_address: str) -> bytes:
        return json.dumps(NOTICE).encode()

    def refusal(address: str) -> bytes:  # the same limit, told as a status
        raise HTTPError(address, 429, "too many", Message(), None)

    def answer(address: str) -> bytes:
        asked.append(address)
        if "EARNINGS_CALENDAR" in address:
            return b"symbol,name,reportDate\n"
        if "LISTING_STATUS" in address:
            return b"symbol,delistingDate\nAAPL,null\n"
        if PRICES in address:
            return json.dumps({"Time Series (Daily)": {}}).encode()
        quarter = {"fiscalDateEnding": "2026-09-30", "reportedDate": "2026-10-30"}
        quarter |= {"reportedEPS": "1", "estimatedEPS": "1"}
        return json.dumps({"quarterlyEarnings": [quarter], "data": []}).encode()

    for limit in (notice, refusal):
        root = tmp_path / limit.__name__
        root.mkdir()
        assert collector.run(root, env, MONDAY, limit) == 1  # nothing of it was kept
        err = capsys.readouterr().err
        assert "alphavantage: a notice of its limit" in err and "hidden123" not in err
        asked.clear()
        collector.run(root, env, MONDAY + timedelta(days=1), answer)
        friday = (MONDAY - timedelta(days=3)).date().toordinal()
        line = collector.LONDON[(friday + 1) % len(collector.LONDON)]
        first = next(a for a in asked if PRICES in a)
        assert f"symbol={line}.LON" in first and asked[0] == first, asked
        assert len(asked) == len(set(asked)), "one question asked twice in an evening"
        asked.clear()
        collector.run(root, env, MONDAY + timedelta(days=1), answer)
        assert not [a for a in asked if f"symbol={line}.LON" in a], "answered, still owed"
