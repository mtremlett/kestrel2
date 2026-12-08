"""orders_parts2: the pre-trade gate enters nothing new on a known market event day (Q8)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.orders import Order, Refused, Sale, Settings, gate
from desk.risk import Standing

TEN_K, PLAIN = Settings(capital=Decimal(10_000)), Standing(Decimal(0), Decimal(0), 0)
SPY = Line("SPY", "US", "USD", 1)


def _buy(day: date | None) -> Order:
    return Order("o-SPY", SPY, 1, Decimal(50), Decimal("0.8"), Decimal(45), session=day)


def test_a_buy_dated_on_an_fomc_day_is_refused_naming_it() -> None:
    with pytest.raises(Refused, match=r"o-SPY: .*no new entry on a day of FOMC \(2026-12-09\)"):
        gate(_buy(date(2026, 12, 9)), TEN_K, {}, PLAIN)
    with pytest.raises(Refused, match="o-SPY: no session dated"):
        gate(_buy(None), TEN_K, {}, PLAIN)
    with pytest.raises(Refused, match="o-SPY: no events for venue 'US' in 2027"):
        gate(_buy(date(2027, 1, 4)), TEN_K, {}, PLAIN)
    gate(_buy(date(2026, 12, 8)), TEN_K, {}, PLAIN)  #: a plain day buys
    gate(Sale("s-SPY", SPY, 1, date(2026, 12, 9)), TEN_K, {"SPY": 1}, PLAIN)  #: a sale sells
