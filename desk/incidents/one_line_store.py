"""incident one_line_store: one held line's history goes wrong on a night, and the desk names that
line once while every other line trades its round (his 4 Dec, O250 (A)): its history read cut
short (timed out, rows locked). Two nights wait on the desk: a split overnight while held passes
desk/day.py's tenfold price check whenever the line opens above a tenth of its close, and the line
gone from LINES while held stops the day in desk/restop.py (`named[symbol]`). The yardstick is never
hurt: a cut in its history stops the whole day (day_money's close owed), a fault requested."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Literal

from desk import book, halt, venues
from desk.incidents.one_line_stops import _filled, _placed
from desk.lines import YARDSTICK
from desk.store_parts import upto

if TYPE_CHECKING:
    from desk.simcity import _Life

STORE_FAULTED = "a held line whose history faults is named once, the rest trade"
LOST = 5  #: the bars of a held line's history a timed-out read never brought


def _symbol(order_id: str) -> str:
    """The line an order id or its one re-send is for."""
    return order_id.removesuffix("-r1").rsplit("-", 1)[-1]


def _money(life: _Life, symbol: str) -> tuple[object, ...]:
    """What the broker holds of the line and the stops it rests for it, each side's."""
    broker = life.pretend
    stops = (broker.resting_stops(zoo).get(symbol) for zoo in (False, True))
    return dict(broker.holdings()).get(symbol), *stops


def one_line_store(life: _Life, on: date) -> str | Literal[False]:
    """One night's cut in one held line's history. Returns the line hurt; False when no held line
    has the day's bar, or no other order was sent: the night stays owed, never judged empty.
    Promised: the day was not stopped, the line is named once on the morning's list, its shares
    and stops are as they were with no order sent for it, and every other order sent (or its one
    re-send) had its fill. The world's own random order faults are not this night's."""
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
    whole, money, seen = life.market[line], _money(life, line.symbol), len(broker.submitted())
    at = upto(whole, on) - 1  #: the day's own bar, whose open is the live price
    life.market[line] = (*whole[: at - LOST], *whole[at:])  #: the read timed out before its last
    broker.place = _placed(broker)  # type: ignore[method-assign, assignment]
    try:
        record = life.live(on)
    finally:
        life.market[line] = whole
        del broker.place
        broker._faults.clear()  # noqa: SLF001 - what no order met is not left waiting
    sent = {i.removesuffix("-r1") for i in broker.submitted()[seen:]}
    others = {i for i in sent if _symbol(i) != line.symbol}
    if not others:
        return False
    named = sum(
        _symbol(b.order_id) == line.symbol
        for listed in halt.morning(life.desk, on).values()
        for b in listed
    )
    untouched = _money(life, line.symbol) == money and others == sent
    traded = all(_filled(broker, i) for i in others)
    life.promise(STORE_FAULTED, record.stopped == 0 and named == 1 and untouched and traded)
    return line.symbol
