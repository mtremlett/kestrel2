"""book.send: a silent place is looked for by its number before the desk stops."""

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
DAY = date(2025, 11, 11)
BAR = Bar(DAY, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)


class _Silent(Pretend):
    """Places the order, then says nothing; the look is answered, never had, or silent too."""

    def __init__(self, look: str) -> None:
        super().__init__({A: (BAR,)}, {})
        self.look = look

    def place(self, order: Order | Sale) -> Report:
        if self.look != "never":
            super().place(order)
        raise TimeoutError("no answer")

    def report(self, order_id: str) -> Report | None:
        if self.look == "dead" and self.submitted():
            raise TimeoutError("no answer to the look")
        told = super().report(order_id)
        if self.look == "working" and told is not None:
            return Report(order_id, told.fills, "still working")
        return told


def _send(root: Path, look: str) -> book.Sent:
    broker = _Silent(look)
    broker.open(DAY)
    book.record_rates(root, DAY, {"GBP": Decimal(1)})
    order = Order("o-1", A, 3, *map(Decimal, (50, 1, 45)))
    return book.send(root, broker, order, Settings(Decimal(1000)))


def test_a_silent_send_the_broker_holds_leaves_the_switch_off_and_one_it_cannot_read_pulls_it(
    tmp_path: Path,
) -> None:
    sent = _send(tmp_path / "held", "held")
    assert sent.filled == 3
    assert book.killed(tmp_path / "held") is None
    never = _send(tmp_path / "never", "never")
    assert never.filled == 0
    assert book.killed(tmp_path / "never") is None
    with pytest.raises(book.Alarm):
        _send(tmp_path / "dead", "dead")
    assert book.killed(tmp_path / "dead") is not None
    with pytest.raises(book.Alarm):
        _send(tmp_path / "working", "working")
