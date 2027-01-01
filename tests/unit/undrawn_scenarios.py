"""Two of SimCity's scenarios that no night draws, lived by the tests of the incidents alone: a
halt on a working buy (19 Nov), and a held line's history cut short or the line gone from LINES
(his 4 Dec, O250 (A))."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from typing import Literal

from desk import book, day_parts, halt, simcity, venues
from desk.incidents.one_line_stops import _filled
from desk.lines import YARDSTICK, Line
from desk.orders import Order
from desk.store_parts import upto

DROPPED = "a halt takes down a buy still working at the broker, and leaves every stop resting"


def dropped(life: simcity._Life, on: date) -> None:
    """A buy is working at the broker when a halt is called (the 19 November VHYG buy). The halt
    must cancel it by its id and leave the stops resting; the day then runs, no order left."""
    held = book.positions(life.desk)
    line = next(x for x in sorted(life.market, key=lambda x: x.symbol) if x.symbol not in held)
    price = life.market[line][-1].close
    order = Order(f"drop-{line.symbol}", line, 1, price, life.rates[line.currency], price / 2)
    life.pretend._working[order.order_id] = order  # noqa: SLF001 - a buy the world's broker holds
    stops, at = life.pretend.stops(), datetime.combine(on, time(7), UTC)
    stopped = halt.stop(life.desk, life.pretend, at, "SimCity halts a working buy")
    life.promise(DROPPED, stopped.cancelled == (order.order_id,) and life.pretend.stops() == stops)
    halt.lift(life.desk, stopped.halt, at, "SimCity lifts it")
    life.live(on)


STORE_FAULTED = "a held line whose history faults is named once, the rest trade"
LOST = 5  #: the bars of a held line's history a timed-out read never brought


def store_night(life: simcity._Life) -> int:
    """The night the world lives, 0 its history cut short, 1 gone from LINES: by its seed, as its
    first eventful day is the one that trades most."""
    return life.seed % 2


def _symbol(order_id: str) -> str:
    """The line an order id, its one re-send or its stop is for."""
    return order_id.removesuffix("-stop").removesuffix("-r1").rsplit("-", 1)[-1]


def _held_of(life: simcity._Life, symbol: str) -> tuple[object, ...]:
    """What the broker holds of the line and the stops it rests for it, each side's."""
    broker = life.pretend
    stops = (broker.resting_stops(zoo).get(symbol) for zoo in (False, True))
    return dict(broker.holdings()).get(symbol), *stops


def _faulted(life: simcity._Life, line: Line, on: date) -> day_parts.Record:
    """The day lived with the line's history cut, or the line gone from LINES; then put back."""
    market, whole = life.market, life.market[line]
    at = upto(whole, on) - 1  #: the day's own bar, whose open is the live price
    if store_night(life):
        life.market = {x: bars for x, bars in market.items() if x != line}
    else:
        life.market = {**market, line: (*whole[: at - LOST], *whole[at:])}  #: the read timed out
    try:
        return life.live(on)
    finally:
        life.market = market


def one_line_store(life: simcity._Life, on: date) -> str | Literal[False]:
    """One night's fault in one held line's store. Returns the line hurt; False when no held line
    has the day's bar, or no other order was sent: the night stays owed, never judged empty.
    Promised: the day was not stopped, the line is named once on the morning's list, its shares
    and stops are as they were with no order sent for it, and every other order sent (or its one
    re-send) had its fill or, met by the world's own broker fault, is named on the list too."""
    held, broker = book.positions(life.desk), life.pretend
    mine = [
        x
        for x in life.begun(on)
        if x.symbol in held
        and x != YARDSTICK
        and venues.sessions(x.venue, on, on)
        and (n := upto(life.market[x], on)) > LOST + 1  #: a bar before the cut stays
        and life.market[x][n - 1].day == on
    ]
    if not mine:
        life.live(on)
        return False
    line = life.rng.choice(mine)
    money, seen = _held_of(life, line.symbol), len(broker.submitted())
    record = _faulted(life, line, on)
    sent = {i.removesuffix("-r1") for i in broker.submitted()[seen:]}
    others = {i for i in sent if _symbol(i) != line.symbol}
    if not others:
        return False
    listed = [
        b.order_id.removesuffix("-r1") for x in halt.morning(life.desk, on).values() for b in x
    ]
    named = sum(_symbol(i) == line.symbol for i in listed)
    untouched = _held_of(life, line.symbol) == money and others == sent
    traded = all(_filled(broker, i) or i in listed for i in others)
    life.promise(STORE_FAULTED, record.stopped == 0 and named == 1 and untouched and traded)
    return line.symbol
