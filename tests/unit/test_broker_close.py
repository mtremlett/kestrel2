"""broker: an order marked for the close fills at the day's close; a plain one at the open."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Order
from desk.store import Bar

A = Line("A", "LSE", "GBP", 1)
MON = date(2025, 11, 10)
ARCHIVE = {A: (Bar(MON, Decimal(50), Decimal(52), Decimal(49), Decimal(51), 1),)}


def test_an_order_marked_for_the_close_fills_at_the_close_and_a_plain_one_at_the_open() -> None:
    broker = Pretend(ARCHIVE, {})
    broker.open(MON)
    plain = Order("o-1", A, 10, Decimal(50), Decimal(1), Decimal(45))
    closing = replace(plain, order_id="o-2", at_close=True)
    (at_open,), (at_close,) = broker.place(plain).fills, broker.place(closing).fills
    assert (at_open.price, at_open.quantity) == (Decimal(50), 10)
    assert (at_close.price, at_close.quantity) == (Decimal(51), 10)
    assert broker.resting_stops() == {"A": (20, Decimal(45))}
