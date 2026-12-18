"""A place the broker gave no answer to is looked for by its number before the desk stops all."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book
from desk.broker import Pretend, Report
from desk.lines import Line
from desk.orders import Order, Sale, Settings
from desk.store import Bar

A, MON = Line("A", "LSE", "GBP", 1), date(2025, 11, 10)


class Silent(Pretend):
    """The broker takes the order (or not) and gives no end to its answer; the look may fail."""

    def __init__(self, *, heard: bool, look_answers: bool) -> None:
        bar = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
        super().__init__({A: (bar,)}, {})
        self.heard, self.look_answers, self.placed = heard, look_answers, False

    def place(self, order: Order | Sale) -> Report:
        if self.heard:
            super().place(order)
        self.placed = True
        raise TimeoutError(f"{order.order_id}: no end to the answer")

    def report(self, order_id: str) -> Report | None:
        if self.placed and not self.look_answers:
            raise ConnectionResetError("the look got no answer")
        return super().report(order_id)


@pytest.mark.parametrize(
    ("heard", "look_answers", "pulled"),
    [(True, True, False), (False, True, True), (True, False, True)],
)
def test_a_silent_send_the_broker_holds_leaves_the_switch_off_and_one_it_cannot_read_pulls_it(
    tmp_path: Path, heard: bool, look_answers: bool, pulled: bool
) -> None:
    broker = Silent(heard=heard, look_answers=look_answers)
    broker.open(MON)
    order = Order("o-1", A, 10, *map(Decimal, (50, 1, 45)))
    try:
        book.send(tmp_path, broker, order, Settings(Decimal(10_000)))
    except book.Alarm:
        assert pulled
    assert (book.killed(tmp_path) is not None) is pulled
    assert broker.submitted().count("o-1") == int(heard)
    if not pulled:
        book.collect(tmp_path, broker)
        assert book.summed(tmp_path) == {"A": 10}
        assert dict(broker.holdings()) == dict(broker.stops())
