"""incident one_line_orders: one line's order meets a fault at the broker on a night (refused, part
filled with the rest cancelled, suspended with the order working), and the desk names that order
once on the morning's list while every other line trades its round (his 4 Dec, O250 (A))."""

from __future__ import annotations

from collections import Counter
from datetime import date
from typing import TYPE_CHECKING, Literal
from zlib import crc32

from desk import halt
from desk.broker import Crash, Fault, Pretend, Report
from desk.orders import Order, Sale

if TYPE_CHECKING:
    from desk.simcity import _Life

FAULTED = "a line whose order the broker faults is named once and every other line trades"
FAULT_NIGHTS = (Fault.REJECT, Fault.PARTIAL, Fault.STRAND)


def fault_of(symbol: str) -> Fault:
    """The fault a line's order meets: the three nights take turns by the line, since the rounds
    that buy at all have little else in common."""
    return FAULT_NIGHTS[crc32(symbol.encode()) % len(FAULT_NIGHTS)]


def one_line_orders(life: _Life, on: date) -> list[str] | Literal[False]:
    """One night's fault in one line's order. The fault is
    met by the first buy of the round; the promise is kept when that order is named once, no
    other order is, none else is left unfilled and the day was not stopped. Returns the faulted
    order's id, or False when the round sent no buy: the night stays owed, never judged empty."""
    broker, hurt = life.pretend, list[str]()

    def faulting(order: Order | Sale) -> Report:
        """The first buy takes the fault; a suspended order is answered as the broker has it."""
        broker._faults.clear()  # noqa: SLF001 - the world's own broker, told what to do
        symbol = order.line.symbol
        if isinstance(order, Order) and not hurt:
            hurt.append(order.order_id)
            broker._faults[symbol] = fault_of(symbol)  # noqa: SLF001 - as above
        broker.buys += isinstance(order, Order)  #: counted as the world counts, its own draw not
        broker.bought[symbol] += isinstance(order, Order)  # counts as the world's own door would
        try:
            return Pretend.place(broker, order)
        except Crash:  #: held working, the desk hears no fill; the broker's day order then lapses
            report = broker._reports[order.order_id]  # noqa: SLF001
            broker.cancel()
            return report

    seen = len(broker.submitted())
    broker.place = faulting  # type: ignore[method-assign]
    try:
        record = life.live(on)
    finally:
        del broker.place
        broker._faults.clear()  # noqa: SLF001 - what no order met is not left waiting
    if not hurt:
        return False  #: no buy today: nothing was hurt, the scenario stays owed
    told = Counter(
        b.order_id.removesuffix("-r1")
        for listed in halt.morning(life.desk, on).values()
        for b in listed
    )
    sent = broker.submitted()[seen:]
    others = {i.removesuffix("-r1") for i in sent} - set(hurt)
    traded = all(r and r.fills for r in map(broker.report, others))
    life.promise(FAULTED, record.stopped == 0 and told[hurt[0]] == 1 and traded)
    return hurt
