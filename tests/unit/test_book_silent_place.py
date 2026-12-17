"""book.send: a place the broker went silent on is looked for by its number before the switch."""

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

A = Line("A", "LSE", "GBP", 1)
DAY = date(2025, 11, 10)


class _Silent(Pretend):
    """Takes the order, then says nothing; its look may be answered or not."""

    def __init__(self, looks: bool) -> None:
        super().__init__(
            {A: (Bar(DAY, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1),)}, {}
        )
        self.looks = looks

    def place(self, order: Order | Sale) -> Report:
        super().place(order)
        self.silent = True
        raise TimeoutError("no answer")

    silent = False

    def report(self, order_id: str) -> Report | None:
        if self.silent and not self.looks:
            raise ValueError("garbled look")
        return super().report(order_id)


def _send(root: Path, broker: _Silent) -> book.Sent:
    broker.open(DAY)
    book.record_rates(root, DAY, {"GBP": Decimal(1)})
    return book.send(
        root, broker, Order("o-1", A, 3, *map(Decimal, (50, 1, 45))), Settings(Decimal(1000))
    )


def test_a_silent_send_the_broker_holds_leaves_the_switch_off_and_one_it_cannot_read_pulls_it(
    tmp_path: Path,
) -> None:
    _send(tmp_path, _Silent(looks=True))
    assert book.killed(tmp_path) is None
    assert (tmp_path / book.GOING).exists()  #: noted for the next step
    with pytest.raises(book.Alarm):
        _send(tmp_path / "b", _Silent(looks=False))
    assert book.killed(tmp_path / "b") is not None
