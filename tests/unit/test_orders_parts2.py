"""orders_parts2: the pre-trade gate enters nothing new on a known market event day (Q8)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.orders import Order, Refused, Sale, Settings, gate
from desk.risk import Standing

TEN_K, SPY = Settings(capital=Decimal(10_000)), Line("SPY", "US", "USD", 1)
EVE, FOMC, AFTER = date(2026, 12, 8), date(2026, 12, 9), date(2026, 12, 10)


def _on(session: date) -> Standing:
    return Standing(Decimal(0), Decimal(0), 0, session=session)


def _buy(day: date | None) -> Order:
    return Order("o-SPY", SPY, 1, Decimal(50), Decimal("0.8"), Decimal(45), session=day)


def test_a_buy_dated_on_an_fomc_day_is_refused_naming_it() -> None:
    """A daily buy is dated its signal's day and enters the next session: the day it enters,
    the session the book stands at, is the one judged (Q8)."""
    with pytest.raises(Refused, match=r"o-SPY: .*no new entry on a day of FOMC \(2026-12-09\)"):
        gate(_buy(EVE), TEN_K, {}, _on(FOMC))  #: decided on its eve, it would enter on the day
    with pytest.raises(Refused, match="o-SPY: no session dated"):
        gate(_buy(None), TEN_K, {}, _on(EVE))
    with pytest.raises(Refused, match="o-SPY: no events for venue 'US' in 2023"):
        gate(_buy(date(2023, 1, 3)), TEN_K, {}, _on(date(2023, 1, 4)))
    gate(_buy(FOMC), TEN_K, {}, _on(AFTER))  #: decided on the day, it enters the day after
    gate(_buy(EVE), TEN_K, {}, _on(EVE))  #: a bar round's buy, entering its own plain day
    gate(Sale("s-SPY", SPY, 1, FOMC), TEN_K, {"SPY": 1}, _on(FOMC))  #: a sale sells
