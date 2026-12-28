"""The asker of companies' filed figures, run by the store that calls it."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

from desk import accounts_ask, accounts_store

NOW = datetime(2026, 12, 1, 12, tzinfo=UTC)
KEY = "made-up-key-0042"


def test_the_store_asks_each_companys_two_kinds_of_filing_slowly_and_a_refusal_leaves_the_rest_owed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Company 7 is asked twice, 9 is refused, 10 is never asked; both are named and owed."""
    asked: list[str] = []
    pauses: list[float] = []

    def fetch(address: str) -> bytes:
        asked.append(address)
        company = int(address.split("cik=")[1].split("&")[0])
        if company == 9:
            raise HTTPError(address, 429, "too many", Message(), None)
        if company == 11:
            raise URLError(address)
        form = "10-K" if "freq=annual" in address else "10-Q"
        row = {"concept": "us-gaap_Assets", "unit": "usd", "value": 5}
        days = {"endDate": "2025-12-31 00:00:00", "filedDate": "2026-02-10 00:00:00"}
        report = {"form": form, **days, "report": {"bs": [row]}}
        data = [] if company == 12 else [report]
        said = 8 if company == 13 else company
        return json.dumps({"cik": str(said), "symbol": "X", "data": data}).encode()

    ask = accounts_ask.asker(KEY, fetch, pauses.append)
    assert accounts_store.main(tmp_path, (7, 9, 10), NOW, ask) == 1
    said = capsys.readouterr()
    assert len(asked) == 3
    assert all("finnhub.io/api/v1/stock/financials-reported" in a for a in asked)
    assert len(pauses) == 2 and all(p >= 1 for p in pauses)
    assert "asking: company 9" in said.err and "10" in said.err.split("asking: company 9")[1]
    assert KEY not in said.out + said.err
    kept = accounts_store.known(tmp_path, 7, "Assets", NOW.date())
    assert [(f.entity, f.value) for f in kept] == [("X", Decimal(5))]
    pages, faults = accounts_ask.asker(KEY, fetch, pauses.append)((11, 12, 13, 7))
    assert [f.split(":")[0] for f in faults] == ["company 11", "company 12", "company 13"]
    assert KEY not in "".join(faults) and list(pages) == [7]
    assert sorted(r["form"] for r in json.loads(pages[7])["data"]) == ["10-K", "10-Q"]
