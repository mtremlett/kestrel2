"""orders_parts2: the pre-trade gate enters nothing new on a known market event day (Q8)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.orders import Order, Refused, Sale, Settings, gate
from desk.risk import Standing

TEN_K, SPY, ISF = (
    Settings(capital=Decimal(10_000)),
    Line("SPY", "US", "USD", 1),
    Line("ISF", "LSE", "GBP", 1),
)
CALM = Standing(Decimal(0), Decimal(0), 0)


def _buy(line: Line, day: date | None) -> Order:
    fx = Decimal(1) if line.currency == "GBP" else Decimal("0.8")
    return Order(f"o-{line.symbol}", line, 1, Decimal(50), fx, Decimal(45), session=day)


def test_a_buy_dated_on_an_fomc_day_is_refused_naming_it() -> None:
    """A buy dated a venue's own event day is refused naming it and the day; one dated no
    session, or a year with no calendar, is refused by name, never passed; a sale sells."""
    fomc, plain = date(2026, 12, 9), date(2026, 12, 10)
    with pytest.raises(Refused, match=r"o-SPY: .*no new entry on a day of FOMC \(2026-12-09\)"):
        gate(_buy(SPY, fomc), TEN_K, {}, CALM)
    with pytest.raises(Refused, match="o-SPY: no session dated"):
        gate(_buy(SPY, None), TEN_K, {}, CALM)
    with pytest.raises(Refused, match="o-SPY: no events for venue 'US' in 2018"):
        gate(_buy(SPY, date(2018, 1, 3)), TEN_K, {}, CALM)
    with pytest.raises(Refused, match=r"o-ISF: .*day of BoE \(2025-12-18\)"):
        gate(_buy(ISF, date(2025, 12, 18)), TEN_K, {}, CALM)
    gate(_buy(ISF, fomc), TEN_K, {}, CALM)  #: the Fed's day is not London's
    gate(_buy(SPY, plain), TEN_K, {}, CALM)
    gate(Sale("s-SPY", SPY, 1, fomc), TEN_K, {"SPY": 1}, CALM)
