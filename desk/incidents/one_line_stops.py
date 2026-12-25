"""incident one_line_stops: one line's stop or fill goes wrong on a night, and the desk names that
line once while every other line trades its round (his 4 Dec, O250 (A); IDTL, 4 Dec): a held
line's stop cancelled so none rests for it, a second stop resting for shares the book lacks, a
fill for a line the book does not know. The night is drawn by the world's seed and the date."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING, Any

from desk import halt
from desk.broker import Pretend, Report
from desk.orders import Order, Sale

if TYPE_CHECKING:
    from desk.simcity import _Life
    from desk.simcity_world import _Counted

STOPS_FAULTED = "a line whose stop or fill is faulty is named once and every other line trades"
STRANGER = "ZZZZ"  #: a name in no line of the desk's
SHARES = 7  #: what the broker holds beyond the book, in the second and third nights


def _placed(broker: _Counted) -> Callable[[Order | Sale], Report]:
    """The door without the world's own random order fault, buys counted as the world counts."""

    def place(order: Order | Sale) -> Report:
        broker._faults.clear()  # noqa: SLF001 - the world's own broker: no fault is left waiting
        broker.buys += isinstance(order, Order)
        broker.bought[order.line.symbol] += isinstance(order, Order)
        return Pretend.place(broker, order)

    return place


def _filled(broker: Pretend, order_id: str) -> bool:
    """The order, or its one re-send, had its fill."""
    return any(r and r.fills for r in map(broker.report, (order_id, f"{order_id}-r1")))


def lived(life: _Life, on: date) -> tuple[Any, bool]:
    """The day lived, and whether the halts it newly called, by the kept halts before and after,
    are all the gap's: a rightful halt the night is not judged on (28 Jan 2020, world 74)."""
    before = len(halt.kept(life.desk))
    record = life.live(on)
    new = halt.kept(life.desk)[before:]
    return record, bool(new) and all(h.by == halt.GAP_CALLER for h in new)


def _lost(life: _Life, symbol: str, zoo: bool) -> Callable[[], None]:
    """The line's resting stop cancelled by hand: none rests for it. A hand puts it back."""
    broker = life.pretend
    level = broker.resting_stops(zoo)[symbol][1]
    broker.cancel_stop(symbol, zoo)

    def back() -> None:
        if dict(broker.holdings()).get(symbol) and symbol not in broker.resting_stops(zoo):
            broker.put_stop_back(symbol, level, zoo)

    return back


def _second(life: _Life, symbol: str, zoo: bool) -> Callable[[], None]:
    """Shares the book lacks rest under a stop of their own beside the line's: two stops rest for
    it. A hand clears them."""
    broker = life.pretend
    level = broker.resting_stops(zoo)[symbol][1]
    broker.inject(symbol, SHARES)
    broker.put_stop_back(symbol, level, not zoo)

    def clear() -> None:
        if symbol in broker.resting_stops(not zoo):
            broker.cancel_stop(symbol, not zoo)
        broker.inject(symbol, -min(SHARES, dict(broker.holdings()).get(symbol, 0)))

    return clear


def _unknown(life: _Life) -> Callable[[], None]:
    """The broker holds shares of a name the desk has no line for. A hand clears them."""
    life.pretend.inject(STRANGER, SHARES)
    return lambda: life.pretend.inject(STRANGER, -dict(life.pretend.holdings()).get(STRANGER, 0))


def one_line_stops(life: _Life, on: date) -> str | bool:
    """One night's fault in one line's stop or fill. Returns the line hurt; False when no line
    rests a stop today, or the line was sold whole: the night stays owed, never judged empty.
    Promised: the day was not stopped, the line is named (once on the morning's list under the
    book; the second night's as a line the book and the broker differ on) and every other order
    sent had its fill."""
    broker, stops = life.pretend, life.pretend.stops()
    night = (life.seed + on.toordinal()) % 3
    if night < 2 and not stops:
        life.live(on)
        return False
    symbol = STRANGER if night == 2 else life.rng.choice(stops)[0]
    zoo = symbol not in dict(broker.sides()[0])
    clear = _unknown(life) if night == 2 else (_lost, _second)[night](life, symbol, zoo)
    seen = len(broker.submitted())
    broker.place = _placed(broker)  # type: ignore[method-assign, assignment]
    try:
        record, gap = lived(life, on)  #: the world's own random order faults are not this night's
    finally:
        del broker.place
        broker._faults.clear()  # noqa: SLF001 - what no order met is not left waiting
    if gap or (night == 0 and not dict(broker.holdings()).get(symbol)):
        clear()  #: a rightful gap halt, or sold whole that day: the night stays owed
        return False
    clear()
    mentions = sum(
        symbol in f"{b.order_id} {b.reason}" for b in halt.morning(life.desk, on)[halt.Blocker.BOOK]
    )
    sent = {i.removesuffix("-r1") for i in broker.submitted()[seen:]}
    others = {i for i in sent if i.rsplit("-", 1)[1] != symbol}
    traded = all(_filled(broker, i) for i in others)
    named = symbol in record.mismatches if night == 1 else mentions == 1
    life.promise(STOPS_FAULTED, record.stopped == 0 and named and traded)
    return symbol
