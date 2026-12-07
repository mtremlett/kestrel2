"""The pre-trade gate's helper checks (desk.orders_parts2), through the one gate."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.orders import Order, Refused, Sale, Settings, gate
from desk.risk import Standing

US, CALM, DAY = Line("U", "US", "USD", 1), Standing(Decimal(0), Decimal(0), 0), date(2026, 12, 8)


def test_a_buy_with_no_session_is_refused_by_name_never_passed() -> None:
    """The event limit reads a buy's day from its session: a buy dated none is refused by name,
    one dated passes, and a sale, undated, is untouched."""
    settings, buy = (
        Settings(Decimal(10_000)),
        Order("b", US, 1, Decimal(10), Decimal("0.8"), Decimal(9)),
    )
    with pytest.raises(Refused, match="b: no session: the event limit will read its day"):
        gate(buy, settings, {}, CALM)
    gate(replace(buy, session=DAY), settings, {}, CALM)
    gate(Sale("s", US, 1), settings, {"U": 1}, CALM)
