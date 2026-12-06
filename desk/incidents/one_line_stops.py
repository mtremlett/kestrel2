"""incident one_line_stops: one line's stop or fill is wrong at the broker on a night (a second
stop rests for a line the desk's own already guards; a fill for a line the book does not know),
and the day's record names that line once while every other line trades its round (his 4 Dec,
O250 (A)). Not drawn here: a stop resting only on the other side (IDTL, 4 Dec), which the
broker's merged stops list shows as guarded, so the desk cannot name it yet."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import TYPE_CHECKING, Literal
from zlib import crc32

from desk import book, day_money
from desk.broker import Pretend, Report
from desk.orders import Order, Sale

if TYPE_CHECKING:
    from desk.simcity import _Life

WRONG = "a line whose stop or fill is wrong is named once and every other line trades"
STRANGER = 7  #: shares of a line the book does not know, found at the broker


def one_line_stops(life: _Life, on: date) -> list[str] | Literal[False]:
    """One night's fault in one line's stop or fill, the two taking turns by the date: a
    held line gets a second stop on the zoo's side, or a free line gets shares from nowhere. The
    promise is kept when the record names that line and no other, no order was refused for it and
    every other order sent was filled. Returns the line, or False when no line is held to hurt:
    the night stays owed."""
    broker, held = life.pretend, sorted(book.positions(life.desk))
    twice = crc32(on.isoformat().encode()) % 2 == 0
    if twice and not held:
        return False
    symbol = held[0] if twice else sorted({x.symbol for x in life.market} - set(held))[0]
    if twice:
        broker._zoo_stops[symbol] = replace(broker._stops[symbol])  # noqa: SLF001 - the world's own
    else:
        broker.inject(symbol, STRANGER)

    def bare(order: Order | Sale) -> Report:
        """The world's own fault draw is left out: this night's fault is the only one."""
        broker._faults.clear()  # noqa: SLF001
        broker.buys += isinstance(order, Order)  #: counted as the world counts
        broker.bought[order.line.symbol] += isinstance(order, Order)
        return Pretend.place(broker, order)

    seen = len(broker.submitted())
    broker.place = bare  # type: ignore[method-assign]
    try:
        record = life.attempt(on)
    finally:
        del broker.place
    if twice:
        del broker._zoo_stops[symbol]  # noqa: SLF001 - the second stop is taken down again
    life.records.append(record)
    named = tuple(m for m in record.mismatches if not day_money.is_owed(m))
    others = [i for i in broker.submitted()[seen:] if not i.endswith(f"-{symbol}")]
    traded = all(r and r.fills for r in map(broker.report, others))
    life.promise(WRONG, record.stopped == 0 and named == (symbol,) and traded)
    return [symbol]
