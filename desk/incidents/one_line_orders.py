"""incident one_line_orders: one line's order fails at the broker on a night (refused, or part
filled with the rest cancelled), and the desk names that line once
on the morning's list while every other line trades its round (his 4 Dec, O250 (A))."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from desk import book, halt
from desk.broker import Fault
from desk.orders import Order, Sale

if TYPE_CHECKING:
    from desk.simcity import _Life

ORDER_ONE_LINE = "a line whose order fails at the broker is named once and every other line trades"
ORDER_REFUSED = "a line whose order the broker refuses is named once and every other line trades"
ORDER_PART = "a line part filled, the rest cancelled, is named once and every other line trades"


def one_line_orders(life: _Life, on: date) -> None:
    """One night's fault in one line's order, the two kinds taking turns by the date: the first
    order the desk sends meets it. The line is named once under the broker's blocker, no round
    is stopped, and the book stays the broker's."""
    promise, fault = ((ORDER_REFUSED, Fault.REJECT), (ORDER_PART, Fault.PARTIAL))[
        on.toordinal() % 2
    ]
    hurt: list[str] = []
    sent = life.pretend.place

    def place(order: Order | Sale) -> object:
        """Send the order on; the first one of the night is the one that meets the fault."""
        if not hurt:
            hurt.append(order.line.symbol)
            life.pretend._faults[order.line.symbol] = fault  # noqa: SLF001 - the world's own broker
        return sent(order)

    life.pretend.place = place  # type: ignore[method-assign, assignment]
    try:
        record = life.live(on)
    finally:
        life.pretend.place = sent  # type: ignore[method-assign]
        for symbol in hurt:
            life.pretend._faults.pop(symbol, None)  # noqa: SLF001 - one night's fault, never the next's
    _lived(life, on, promise, hurt, record.stopped)


def _lived(life: _Life, on: date, promise: str, hurt: list[str], stopped: int | None) -> None:
    """The night judged. A night the desk sent no order has no line to hurt and keeps nothing to
    prove; one that met the fault names the line once, and only it, under the broker's blocker."""
    ids = [b.order_id for b in halt.morning(life.desk, on)[halt.Blocker.BROKER]]
    named = [i for i in ids if i.removesuffix("-r1").rsplit("-", 1)[-1] in hurt]
    level = dict(book.positions(life.desk)) == dict(life.pretend.holdings())
    met = len(named) == 1 and len(ids) == 1
    life.promise(promise, stopped == 0 and level and (met or not hurt))
