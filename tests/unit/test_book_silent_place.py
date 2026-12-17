"""A place the broker went silent on is looked for by its number before the desk stops all."""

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


def test_a_silent_send_the_broker_holds_leaves_the_switch_off_and_one_it_cannot_read_pulls_it(
    tmp_path: Path,
) -> None:
    bar = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    held, dark = (Pretend({A: (bar,)}, {}) for _ in range(2))
    for broker in (held, dark):
        broker.open(MON)
    buy, room = Order("o-1", A, 10, *map(Decimal, (50, 1, 45))), Settings(Decimal(10_000))
    place = held.place

    def silent_after_arriving(order: Order | Sale) -> Report:
        place(order)  #: it arrived; the answer never did
        raise TimeoutError("no answer")

    def silent(order: Order | Sale) -> Report:
        assert order.order_id
        raise TimeoutError("no answer")

    def unreadable(order_id: str) -> Report | None:
        if (tmp_path / "dark" / book.GOING).exists():  #: the first look, before the place, is fine
            raise ValueError(f"{order_id}: the look too got no answer")
        return None

    held.place = silent_after_arriving  # type: ignore[method-assign]
    book.send(tmp_path / "held", held, buy, room)
    assert book.killed(tmp_path / "held") is None
    assert (tmp_path / "held" / book.GOING).exists(), "kept noted for the next step"

    dark.place, dark.report = silent, unreadable  # type: ignore[method-assign]
    with pytest.raises(book.Alarm, match="kill switch is on"):
        book.send(tmp_path / "dark", dark, buy, room)
    assert book.killed(tmp_path / "dark") is not None
