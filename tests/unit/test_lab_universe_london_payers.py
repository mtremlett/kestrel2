"""A night keeps each London fund that pays with its dividends in."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars
from desk.lines import LINES, TAG, Line
from desk.store import Bar
from lab import universe

PAYERS = ("VUSA", "EQQQ", "IDTL")
PRICES = tuple(
    Bar(date(2026, 12, 2) + timedelta(n), price, price, price, price, 1000)
    for n, price in enumerate((Decimal(80), Decimal("80.1"), Decimal("80.2")))
)


def _ask(line: Line, _day: date, **_: object) -> tuple[Bar, ...]:
    if line.venue == "LSE" and line.symbol.removesuffix(TAG) in PAYERS:
        return PRICES
    raise TimeoutError("not this test's line")


def test_the_london_funds_that_pay_are_kept_with_their_dividends(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for others in ("SHARES_ADJUSTED", "REFERENCE_SERIES"):
        monkeypatch.setattr(universe, others, ())
    lines = [line for line in LINES if line.venue == "LSE" and line.symbol in PAYERS]
    assert len(lines) == len(PAYERS)
    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as opened:
        for line in lines:
            opened.days(line, list(PRICES))
    universe.nightly(tmp_path, date(2026, 12, 8), universe.SP500[:1], _ask, whole=_ask)
    for line in lines:
        twin = replace(line, symbol=line.symbol + TAG, adjusted=True)
        try:
            kept = tuple(bars.daily(tmp_path / bars.LIVE, twin))
        except LookupError:
            kept = ()
        assert kept == PRICES, line.symbol
