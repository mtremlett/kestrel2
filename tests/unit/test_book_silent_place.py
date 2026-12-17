"""book.send: a place the broker gave no answer to is looked for by its number first."""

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
TUE = date(2025, 11, 11)


class _Silent(Pretend):
    """The gateway takes the order, then says nothing; its look answers or stays silent too."""

    def __init__(self, looks: bool, fails: type[Exception] = TimeoutError) -> None:
        super().__init__(
            {A: (Bar(TUE, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1),)}, {}
        )
        self.looks, self.fails = looks, fails

    def place(self, order: Order | Sale) -> Report:
        super().place(order)
        raise TimeoutError(f"{order.order_id}: no answer")

    def report(self, order_id: str) -> Report | None:
        if not self.looks and self.submitted():
            raise self.fails("no answer to the look either")
        return super().report(order_id)


def _send(root: Path, broker: _Silent) -> book.Sent:
    broker.open(TUE)
    book.record_rates(root, TUE, {"GBP": Decimal(1)})
    order = Order("o-1", A, 3, *map(Decimal, (50, 1, 45)))
    return book.send(root, broker, order, Settings(Decimal(1000)))


def test_a_silent_send_the_broker_holds_leaves_the_switch_off_and_one_it_cannot_read_pulls_it(
    tmp_path: Path,
) -> None:
    held = tmp_path / "held"
    held.mkdir()
    assert "no answer" in str(_send(held, _Silent(True)).reason)
    assert book.killed(held) is None
    assert (held / book.GOING).exists()
    for n, failure in enumerate((TimeoutError, ConnectionError, ValueError)):
        unread = tmp_path / str(n)
        unread.mkdir()
        with pytest.raises(book.Alarm):
            _send(unread, _Silent(False, failure))
        assert book.killed(unread) is not None
