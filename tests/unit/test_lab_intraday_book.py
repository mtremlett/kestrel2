"""An intraday rule's trades on two lines: one pooled verdict, one book of dated pounds."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest
from test_lab_rung import FREE

from desk.lines import LINES
from lab import basket, intraday_book
from lab.cell import Trade
from lab.intraday_names import INTRADAY_NAMES
from lab.rung import Priced

MONDAY = date(2024, 1, 8)
RULE = INTRADAY_NAMES[0]
COST = replace(FREE, commission=Decimal(1))


def _trade(day: date, received: int, ends: date | None = None) -> Priced:
    """One share bought for 100 pounds, sold for `received`, a pound's commission."""
    end = ends or day
    return Priced(Trade(day, end), 1, Decimal(100), Decimal(received), COST, (day, end), None)


def test_an_intraday_rules_trades_pool_into_one_verdict_and_one_book_of_dated_pounds() -> None:
    one, two = LINES[0], LINES[1]
    tuesday = MONDAY + timedelta(days=1)
    a = intraday_book.verdict(
        RULE, one, (_trade(MONDAY, 103), _trade(tuesday, 99)), MONDAY, tuesday, "d"
    )
    b = intraday_book.verdict(RULE, two, (_trade(MONDAY, 105),), MONDAY, tuesday, "d")
    assert len(basket.pool([a, b]).trades) == 3
    assert intraday_book.days([a, b]) == {MONDAY: Decimal(2) + Decimal(4), tuesday: Decimal(-2)}
    over = intraday_book.verdict(RULE, one, (_trade(MONDAY, 103, tuesday),), MONDAY, tuesday, "d")
    with pytest.raises(ValueError, match="overnight"):
        intraday_book.days([over])
