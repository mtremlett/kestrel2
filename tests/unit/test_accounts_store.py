"""The company accounts kept in the long database, asked again only when owed."""

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import accounts_store

NOW = datetime(2026, 12, 1, 12, tzinfo=UTC)


def _page(company: int, value: object) -> bytes:
    """A made-up company's filing of one figure, in the listed service's shape."""
    row = {"concept": "us-gaap_Assets", "unit": "usd", "value": value}
    filing = {"endDate": "2025-12-31", "filedDate": "2026-02-10", "report": {"bs": [row]}}
    return json.dumps({"cik": str(company), "data": [filing]}).encode()


def test_the_accounts_are_kept_once_a_day_and_a_company_refused_is_named_and_owed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One company's bad file keeps nothing of it, is named, and is asked again; the rest stay."""
    asked: list[tuple[int, ...]] = []
    pages = {7: _page(7, 100), 8: _page(8, "much")}

    def ask(companies: Sequence[int]) -> tuple[dict[int, bytes], tuple[str, ...]]:
        asked.append(tuple(companies))
        return {company: pages[company] for company in companies}, ()

    def told(company: int, day: date) -> list[Decimal]:
        return [f.value for f in accounts_store.known(tmp_path, company, "Assets", day)]

    assert accounts_store.main(tmp_path, (7, 8), NOW, ask) == 1
    assert "8" in capsys.readouterr().err
    assert told(7, date(2026, 2, 11)) == [Decimal(100)]
    assert told(7, date(2026, 2, 10)) == told(8, date(2026, 12, 1)) == []
    pages[8] = _page(8, 50)
    assert accounts_store.main(tmp_path, (7, 8), NOW + timedelta(hours=1), ask) == 0
    assert told(8, date(2026, 12, 1)) == [Decimal(50)]
    capsys.readouterr()
    assert accounts_store.main(tmp_path, (7, 8), NOW + timedelta(hours=2), ask) == 0
    assert "2 fresh" in capsys.readouterr().out
    assert accounts_store.main(tmp_path, (7, 8), NOW + timedelta(days=1), ask) == 0
    assert asked == [(7, 8), (8,), (7, 8)]
    assert told(7, date(2026, 12, 1)) == [Decimal(100)]
