"""dividends: past dividends, asked by the evening collection, known from the next day."""

from __future__ import annotations

import json
from datetime import date

import pytest

from desk import collector, dividends


def _body(*rows: tuple[str, str, str]) -> bytes:
    keys = ("ex_dividend_date", "declaration_date", "amount")
    told = [dict(zip(keys, row, strict=True)) for row in rows]
    return json.dumps({"symbol": "IBM", "data": told}).encode()


def test_the_evening_collection_asks_past_dividends_and_each_is_known_the_day_after_it_could_be() -> (  # noqa: E501 the card names it
    None
):
    (source,) = [s for s in collector.SOURCES if s.read.__module__ == "desk.dividends"]
    ((_, address),) = source.asks("k", date(2026, 12, 28))
    assert "function=DIVIDENDS&symbol=" in address and address.endswith("apikey=k")
    held = dividends.read(
        "IBM", _body(("2024-05-09", "2024-04-30", "1.67"), ("2024-02-08", "None", "1.66"))
    )
    assert [d.ex_day for d in held] == [date(2024, 2, 8), date(2024, 5, 9)]
    assert dividends.known(held, date(2024, 2, 8)) == ()
    assert dividends.known(held, date(2024, 2, 9)) == held[:1]
    assert dividends.known(held, date(2024, 4, 30)) == held[:1]
    assert dividends.known(held, date(2024, 5, 1)) == held
    assert dividends.read("IBM", _body()) == ()  # a company that has paid none
    for declared, amount in (("2024-05-10", "1.67"), ("2024-04-30", "None"), ("None", "0")):
        with pytest.raises(ValueError, match="IBM.*2024-05-09"):
            dividends.read("IBM", _body(("2024-05-09", declared, amount)))
    with pytest.raises(KeyError):  # a rate-limit note is never read as "paid none"
        dividends.read("IBM", b'{"Information": "slow down"}')
    assert source.kind == dividends.PAST_DIVIDEND != collector.EARNINGS
