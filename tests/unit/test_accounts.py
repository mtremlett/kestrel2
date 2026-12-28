"""A company's own figures from the listed service, known from the day after filing."""

import json
from datetime import date
from decimal import Decimal

import pytest

from desk import accounts

YEAR = {"startDate": "2024-01-01 00:00:00", "endDate": "2024-12-31 00:00:00"}


def _reported(*filings: tuple[str, object], **spoiled: object) -> bytes:
    """A made-up company's year, filed then restated, in the listed service's shape."""
    data = [
        YEAR | {"filedDate": f"{filed} 00:00:00", "report": {
            "ic": [{"concept": "us-gaap_Revenues", "unit": "usd", "value": revenue}],
            "bs": [{"concept": "us-gaap:Assets", "unit": "usd", "value": 5000}],
            "cf": [{"concept": "made_Own", "unit": "usd", "value": -1.25}],
        }} | spoiled
        for filed, revenue in filings
    ]  # fmt: skip
    return json.dumps({"cik": "9", "symbol": "MADE", "data": data}).encode()


def test_a_figure_is_known_from_the_day_after_it_was_filed_and_a_restated_one_never_before() -> (
    None
):
    """A later year stands beside the first; no filing day, or one too early, is refused."""
    later = {"startDate": "2025-01-01", "endDate": "2025-12-31"}
    both = json.loads(_reported(("2025-02-20", 1000)))
    both["data"] += json.loads(_reported(("2026-02-20", 2000), **later))["data"]
    figures = accounts.read_reported(json.dumps(both).encode())
    told = accounts.known(figures, "Revenues", date(2026, 2, 21))
    assert [f.value for f in told] == [Decimal(1000), Decimal(2000)]
    for bad in ({"filedDate": None}, {"filedDate": "2024-12-30"}, {"startDate": None}):
        with pytest.raises(ValueError, match="Revenues"):
            accounts.read_reported(_reported(("2025-02-20", 1000), **bad))


def test_a_companys_figures_as_reported_by_the_listed_service_are_known_from_the_day_after_filing() -> (  # noqa: E501 - the card names this check
    None
):
    """Nothing on the filing day, the first figure after it, the restated one after its own day."""
    figures = accounts.read_reported(_reported(("2025-02-20", 1000), ("2025-06-01", 1100)))

    def told(name: str, *day: int) -> list[tuple[int, str, date, date, Decimal]]:
        return [
            (f.company, f.unit, f.start, f.end, f.value)
            for f in accounts.known(figures, name, date(*day))
        ]

    first, last = date(2024, 1, 1), date(2024, 12, 31)
    assert told("Revenues", 2025, 2, 20) == []
    assert told("Revenues", 2025, 2, 21) == [(9, "usd", first, last, Decimal(1000))]
    assert told("Revenues", 2025, 6, 2) == [(9, "usd", first, last, Decimal(1100))]
    assert told("Assets", 2025, 2, 21) == [(9, "usd", last, last, Decimal(5000))]
    assert told("made_Own", 2025, 2, 21) == [(9, "usd", first, last, Decimal("-1.25"))]
    with pytest.raises(ValueError, match="Revenues"):
        accounts.read_reported(_reported(("2025-02-20", "N/A")))
