"""book - THE LEDGER AND THE BOOK. Fills are written under the broker's own ids; the book is
their sum, and reconciling compares it with the broker's positions. The send path keeps the kill
switch's record, sends nothing while it is on, notes each order, and cancels what a dead desk
left working. The sums over the fills (whose each is, the shares held, the round trips, the
interest; conformance trades a cost of their own) are desk.book_fills's, given from here."""

from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import astuple, dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from enum import Enum
from functools import partial
from pathlib import Path
from types import MappingProxyType, ModuleType

from desk import doubt, halt, venues
from desk.book_fills import _NONE as _NONE
from desk.book_fills import INC as INC
from desk.book_fills import Rate as Rate
from desk.book_fills import RoundTrip as RoundTrip
from desk.book_fills import Side as Side
from desk.book_fills import _rate_owed as _rate_owed
from desk.book_fills import _unrated as _unrated
from desk.book_fills import attributed as attributed
from desk.book_fills import conformance_cost as conformance_cost
from desk.book_fills import currency_gain as currency_gain
from desk.book_fills import dealt as dealt
from desk.book_fills import holders as holders
from desk.book_fills import interest as interest
from desk.book_fills import kind as kind
from desk.book_fills import open_currency_gain as open_currency_gain
from desk.book_fills import own as own
from desk.book_fills import owners as owners
from desk.book_fills import positions as positions
from desk.book_fills import round_trips as round_trips
from desk.book_fills import side as side
from desk.book_fills import side_of as side_of
from desk.book_fills import summed as summed
from desk.book_fills import told as told
from desk.book_held import _five_times, _within_pot
from desk.book_parts import CANCELS as CANCELS
from desk.book_parts import RATES as RATES
from desk.book_parts import SWITCH as SWITCH
from desk.book_parts import TURNS, buy_stopped, entry, keep_cancelled, retry_id
from desk.book_parts import Switch as Switch
from desk.book_parts import keep as keep
from desk.book_parts import killed as killed
from desk.book_parts import pounds_per as pounds_per
from desk.book_parts import rate as rate
from desk.book_parts import rates_kept as rates_kept
from desk.book_parts import record_rates as record_rates
from desk.book_parts import switch as switch
from desk.book_parts import unless_killed as _unless_killed
from desk.book_parts2 import COLUMNS as COLUMNS
from desk.book_parts2 import LEDGER as LEDGER
from desk.book_parts2 import LEVELS as LEVELS
from desk.book_parts2 import STOPS as STOPS
from desk.book_parts2 import _ledger, _sizes, at_risk, keep_size, rest
from desk.book_parts2 import _record as _record
from desk.book_parts2 import _revision as _revision
from desk.book_parts2 import adopt as adopt
from desk.book_parts2 import fills as fills
from desk.book_parts2 import found as found
from desk.book_parts2 import levels as levels
from desk.broker import Broker, Crash, Disconnected, Fill, Pretend, Report
from desk.halt import Blocker, Stopped
from desk.handpark import is_foreign
from desk.lines import TRADED, Line
from desk.orders import (
    REAL_MONEY_LINES,
    Order,
    Refused,
    Sale,
    Settings,
    gapped,
    gate,
    stop_under,
)
from desk.risk import ORDERS_PER_MINUTE, Exposure, Standing, next_send_moment
from desk.rollup import Candle
from desk.store import Bar
from desk.store_parts import _hundredfold

LAST_TWO_WITHIN = 10  #: calendar days: a venue's last two sessions are always in them
GOING = "going.csv"  #: the order at the broker's door, until the desk has its answer
RESTS = timedelta(days=14)  #: how far back an unfilled buy is asked after
STILL_WORKING = ("working", "still to be done")  #: the pretend's and the paper door's words


def turn(root: Path, to: Switch, at: datetime, why: str) -> None:
    """Write on the kill switch's record what happened to it, when (UTC), and why."""
    record = (*switch(root), entry(at, to, why))
    keep(root / SWITCH, [TURNS, *((t.isoformat(), s.value, w) for t, s, w in record)])


class Alarm(Exception):
    """The broker's place failed in a way the desk does not know: the kill switch is on."""


class Reach(Enum):
    """How far a broker fault reaches: the one order, its line, or the whole desk."""

    ORDER = "order"
    LINE = "line"
    DESK = "desk"


def cancel_all(root: Path, broker: Broker, day: date) -> tuple[str, ...]:
    """The desk's one way to cancel: the broker cancels what is working, and each order id the
    desk itself cancelled is kept by day. A refused cancel keeps the ones cancelled beside it,
    then still ends the pass with its refusal, naming every order refused."""
    try:
        ids = tuple(broker.cancel())
    except _placing().NotCancelled as refused:
        keep_cancelled(root, refused.cancelled, day)
        raise
    keep_cancelled(root, ids, day)
    return ids


def _placing() -> ModuleType:
    """The placing module, loaded on use: placing reaches book through paper, a load cycle."""
    from desk import placing  # noqa: PLC0415 - placing reaches book through paper: a load cycle

    return placing


def reach(error: BaseException, *, sent: bool) -> Reach:
    """THE ONE HOME of how far a broker fault reaches. A refusal or a dropped link before the
    order arrived ends that order alone; a stop the broker ended ends its line;
    a desk that died, a cancel refused, or an order the broker may hold and the desk knows
    nothing of (sent), stops the whole desk (the kill switch). A fault met by none
    of these and not sent is refused loudly, never read as harmless."""
    placing = _placing()
    if isinstance(error, Crash | placing.NotCancelled):  #: an order the broker may still hold
        return Reach.DESK
    if isinstance(error, Refused | Disconnected):
        return Reach.ORDER
    if isinstance(error, placing.Unprotected):
        return Reach.LINE
    if sent:
        return Reach.DESK
    raise TypeError(f"a broker fault with no known reach: {error!r}")


@dataclass(frozen=True)
class Sent:
    order_id: str
    filled: int
    reason: str | None  #: why it did not fill completely; None only when it did
    blocker: Blocker | None = None  #: what stood in its way: named with the reason, or neither
    asked: int = 0  #: the shares its order asked for once sized; 0 where it never was
    sale: Sale | None = field(default=None, compare=False)  #: the sale this send put there (_gone)

    def __post_init__(self) -> None:
        if (self.reason is None) != (self.blocker is None):
            raise ValueError(f"{self.order_id}: {self.reason!r} with the blocker {self.blocker}")


@dataclass(frozen=True)
class Difference:
    """One entry of a broker's that is not the desk's book."""

    name: str  #: what is held, in the words the book and the broker's entries share
    broker: Decimal | int  #: the shares the broker's entry gives; 0 when it gives no entry
    book: int  #: the shares the desk's book holds of it; 0 when it holds none


#: what the gate holds a buy to: the standing, the exposure, the moves, the pounds traded
Limits = tuple[
    Standing | None, Exposure | None, Mapping[str, tuple[float, ...]] | None, Decimal | None
]
#: each of the Limits, then the order's price age, in the words a buy without it is refused by
LIMITS_SAID = (
    "where the book stands",
    "the pounds each market controls",
    "the daily moves",
    "the pounds the line traded",
    "how old its price is",
)
Tell = Callable[[str, str], None]  #: the door to his phone: a message's name, then its words
Reckoning = tuple[dict[str, int], tuple[str, ...], set[str], tuple[Difference, ...]]


def send(
    root: Path,
    broker: Broker,
    order: Order | Sale,
    settings: Settings,
    tell: Tell | None = None,
    standing: Standing | None = None,
    exposure: Exposure | None = None,
    moves: Mapping[str, tuple[float, ...]] | None = None,
    traded: Decimal | None = None,
    sent: tuple[datetime, ...] | None = None,
    now: datetime | None = None,
) -> Sent:
    """Ask the broker what it did with the order's id, so a desk that restarts never sends it
    twice; if it never received it, gate it and send it. Fills are recorded, a buy's stop rests
    at the broker. A line the book is not the broker's on is not bought, and sells only if its
    shares agree; every other line trades. Kill switch on: nothing is sent; a halt: no buy. Every
    refusal names its blocker (Stopped). A place that fails unknown pulls the kill switch; one that
    disagrees halts buying and is told (tell). The gate refuses a buy past a limit given (None
    checks nothing, save as _all_given asks). Ten orders in a minute hold the next."""
    path = root / "sent_moments.csv"
    held = _held(order, _moments(path) if sent is None and now else sent, now)
    judged = partial(collect, lines=(*TRADED, order.line), settings=settings, tell=tell)
    try:  #: every broker read before the place: nothing placed by this send, it ends alone
        limits = standing, exposure, moves, traded
        order, report = _cleared(root, broker, order, settings, limits, judged, tell, held)
    except _Held as waits:
        return Sent(order.order_id, 0, str(waits), Blocker.GATE)
    except Disconnected as lost:
        return Sent(order.order_id, 0, str(lost), Blocker.BROKER)
    if new := report is None:
        try:
            report = _place(root, broker, order, tell, judged)
        except Disconnected as lost:  #: never received: stated, and sent again next time
            return Sent(order.order_id, 0, str(lost), Blocker.BROKER)
        if now:  #: a drill's or an order test's send gives no moment, and is never counted
            with path.open("a", encoding="utf-8") as kept:
                kept.write(f"{now.isoformat()}\n")
    filled, why = sum(abs(f.quantity) for f in report.fills), report.reason
    gone = _gone(order, filled, why or "") if new else None
    try:
        judged(root, broker)  #: a stop sold on its buy's day
    except Disconnected as lost:  #: placed and answered: the next send's collect judges its gap
        why = str(lost)
    return Sent(order.order_id, filled, why, None if why is None else Blocker.BROKER, sale=gone)


def _gone(order: Order | Sale, filled: int, said: str) -> Sale | None:
    """The sale the broker took: shares of it done, or its words say it works there; else None."""
    return order if isinstance(order, Sale) and (filled or _working(said)) else None


def _days_fills(root: Path, order: Order | Sale) -> tuple[Fill, ...]:
    """The fills of the day the order trades: today for one dated today or, as the daily round
    dates it, the venue's session before; else the day it is dated (RB-1142)."""
    today = datetime.now(UTC).date()
    near = venues.sessions(order.line.venue, today - timedelta(LAST_TWO_WITHIN), today)
    day = today if near[-2:] == (order.session, today) else order.session or today
    return tuple(f for f in fills(root) if f.day == day)


class _Held(Stopped):
    """An order held for the minute's order rate: the send answers it, it is no refusal raised."""


def _moments(path: Path) -> tuple[datetime, ...]:
    """The moments the one send kept for its orders; none when it has sent none yet."""
    if not path.exists():
        return ()
    words = path.read_text(encoding="utf-8").split()  # bounded: one line per order sent
    return tuple(datetime.fromisoformat(t) for t in words)


def _held(
    order: Order | Sale, sent: tuple[datetime, ...] | None, now: datetime | None
) -> str | None:
    """The gate's words on an order sent with ten already in the last minute, else None."""
    if sent is None or now is None or (may := next_send_moment(sent, now)) <= now:
        return None
    full = f"{ORDERS_PER_MINUTE} orders in a minute"
    return f"{order.order_id}: not sent, {full}; may go {may:%H:%M:%S}"


def _cleared(
    root: Path,
    broker: Broker,
    order: Order | Sale,
    settings: Settings,
    limits: Limits,
    judged: Callable[[Path, Broker], None],
    tell: Tell | None,
    hold: str | None,
) -> tuple[Order | Sale, Report | None]:
    """Every broker read before the place: the order's report, the account; the gate and the kill
    switch. A refusal raises Stopped; a report found means nothing is to be sent."""
    _settle(root, broker)
    order, report = _asked(root, broker, order)
    if report is None:
        _unless_stopped(root, order)  #: the kill switch speaks first: the rate never holds it
        if hold is not None:  #: only an order the broker never received waits its turn
            raise _Held(Blocker.GATE, hold)
        below = {s: n for s, n in summed(root).items() if n < 0 and s == order.line.symbol}
        held, differ, unsure, _ = _compare(root, broker, below, judged)  #: positions hold no short
        sale = isinstance(order, Sale) or bool(below)  #: a buy-back: the account short as well
        if order.line.symbol in (unsure if sale else differ):  #: one line never stops the others
            words = f"{order.order_id}: not sent, the book is not the broker's on {list(differ)}"
            raise Stopped(Blocker.BOOK, words)
        if isinstance(order, Order) and not below:  #: a buy-back to flat is asked nothing
            _all_given(order, settings, limits, broker)
            doubt.ask(root, order, tell or (lambda *_: None))
        try:
            mine = held if isinstance(order, Sale) else side(root, held, order.order_id)
            risk = at_risk(root, mine, order, kind)
            bought = None if limits[0] is None else _days_fills(root, order)
            at_work = partial(working, root, broker, order.session or datetime.now(UTC).date())
            five = None if limits[0] is None or below else _five_times(root, order, at_work)
            at_broker, shares = _lines_held(broker, settings), {**mine, **below}
            old, bar = (isinstance(order, Order) and order.aged) or (None, None)  #: not told
            gate(order, at_broker, shares, *limits, risk, bought, old, bar, five)
            if isinstance(order, Order) and not below:
                _within_pot(root, order, settings, at_work)
        except Refused as refused:
            raise Stopped(Blocker.GATE, str(refused)) from refused
        _unless_stopped(root, order)  #: read again, at the last moment before it goes
    return order, report


def _lines_held(broker: Broker, settings: Settings) -> Settings:
    """The settings a buy at this broker is gated by: twenty lines are paper's alone (his 27 Dec),
    so any broker but the pretend one and the paper account's is real money, held to its five."""
    if isinstance(broker, Pretend):
        return settings
    on_paper = isinstance(broker, _placing().Paper)
    return settings if on_paper else replace(settings, lines=min(settings.lines, REAL_MONEY_LINES))


def _working(said: str) -> bool:
    """Whether the broker's words say an order still works there."""
    return any(word in said for word in STILL_WORKING)


def working(root: Path, broker: Broker, day: date) -> dict[str, Decimal]:
    """THE BUYS AT WORK, every side's: each buy placed in the RESTS to the day whose shares the
    ledger lacks and the broker works, or filled since, at their part of the cost kept as sized."""
    had, since, at_work = Counter[str](), f"{day - RESTS:%Y%m%d}", dict[str, Decimal]()
    for f in fills(root):
        had[f.order_id] += f.quantity
    for name, row in _sizes(root).items():
        asked, at_cost = int(row[1]), Decimal(row[5])
        if name[:8] < since or had[name] >= asked or (word := broker.report(name)) is None:
            continue
        ended = word.reason is not None and not _working(word.reason)
        whole = sum(f.quantity for f in word.fills) if ended else asked
        if (left := whole - had[name]) > 0:
            at_work[name] = at_cost * left / asked
    return at_work


def _all_given(order: Order, settings: Settings, limits: Limits, broker: Broker) -> None:
    """Refuses a buy lacking an input of the gate, naming each (RB-789); an empty one is given. The
    day's send (marked by its one pot) gives all five, whichever side buys. The order test's buys
    at the account's broker give their price's age alone: they buy one share at a time in a book
    of the test's own; the day's third buy of a line is the run's last, so the limit of buys a
    line a day would refuse a second try, and a counted paper day asks one clean run."""
    asked = tuple(zip(LIMITS_SAID, (*limits, order.aged), strict=True))
    if settings.pot is None:
        tested = "-conf" in order.order_id or "-zoo_conf" in order.order_id  #: its names' fronts
        asked = asked[-1:] if tested and not isinstance(broker, Pretend) else ()
    if left := ", ".join(said for said, x in asked if x is None):
        raise Stopped(Blocker.GATE, f"{order.order_id}: not sent, the gate was not given {left}")


def _asked(root: Path, broker: Broker, order: Order | Sale) -> tuple[Order | Sale, Report | None]:
    """The order, and the broker's report of it: asked again once under a fresh id (same gate)."""
    report = broker.report(order.order_id)
    if again := retry_id(root, order.order_id, report, datetime.now(UTC).date()):
        return replace(order, order_id=again), broker.report(again)
    return order, report


def _place(
    root: Path,
    broker: Broker,
    order: Order | Sale,
    tell: Tell | None,
    judged: Callable[[Path, Broker], None] | None = None,
) -> Report:
    """The order goes to the broker, the desk's note of it kept until it has the last answer."""
    going = root / GOING
    if isinstance(order, Order):  #: the broker may lose a buy's stop; its rate prices its risk
        rest(root, order)
        keep_size(root, order)
    keep(going, [(order.order_id,)])
    try:
        report = broker.place(order)
    except Crash:
        raise
    except Exception as error:  # noqa: BLE001 - unknown: the desk does not guess; _disagreed alarms
        if reach(error, sent=True) is Reach.ORDER:  #: Disconnected: unknown whether it arrived,
            if isinstance(error, Refused):  #: the note stays for _settle; a refusal never arrived
                going.unlink()
            raise
        report = _disagreed(root, broker, order, error, tell, judged)
    going.unlink()
    return report


def _disagreed(
    root: Path,
    broker: Broker,
    order: Order | Sale,
    error: Exception,
    tell: Tell | None,
    judged: Callable[[Path, Broker], None] | None = None,
) -> Report:
    """THE BROKER'S WORD, FILLS AND ACCOUNT DO NOT AGREE after the order has gone (Unprotected):
    buying is halted until he lifts it, he is told (tell), the broker's report given, so it is never
    sent again. With no one to tell, the line is read once more: if found as the book has it, the
    disagreement is raised for the caller, the switch left off (one line never stops the rest).
    Else, or a place failed unknown, the kill switch is pulled, Alarm raised."""
    disagrees = reach(error, sent=True) is Reach.LINE
    buy_silence = isinstance(error, TimeoutError) and isinstance(order, Order)  #: not a sale
    held = _looked_for(broker, order) if buy_silence else None
    if held is not None and held.reason is None and not _unfound(root, broker, order.line, judged):
        return held  #: filled whole at the broker: known
    unread = _unfound(root, broker, order.line, judged) if disagrees and tell is None else ""
    if disagrees and tell is None and not unread:
        (root / GOING).unlink()  #: the broker answered: its word of the order is read by its id
        raise error
    if tell is None or not disagrees:
        words = f"{order.order_id}: place failed with {error!r}{unread}; the kill switch is on"
        turn(root, Switch.ON, datetime.now(UTC), words)
        cancel_all(root, broker, datetime.now(UTC).date())
        raise Alarm(words) from error
    words = f"{order.order_id}: the broker's word, fills and account do not agree: {error}"
    why = f"{words}; no buy goes until he lifts this"
    halt.stop(root, broker, datetime.now(UTC), why, by="send path")
    tell(f"disagree {order.order_id}", f"{words}. Buying is halted; sales go on.")
    return broker.report(order.order_id) or Report(order.order_id, (), words)


def _looked_for(broker: Broker, order: Order | Sale) -> Report | None:
    """A silent place is looked for once by its number: the broker's report of it, or None when
    the broker holds nothing under it or gives no answer to the look either (a true unknown)."""
    try:
        return broker.report(order.order_id)
    except (Disconnected, TimeoutError, RuntimeError, OSError, LookupError, ValueError):  #: unknown
        return None


def _unfound(
    root: Path, broker: Broker, line: Line, judged: Callable[[Path, Broker], None] | None
) -> str:
    """Why the line is not found as the book has it: nothing ("") only when a read that COMPLETED
    finds the book the broker's on it, every share under its stop. One that cannot finish is said,
    never taken as agreement (B1). The send's own collect (judged) reads the fills: a gap halts."""
    try:
        differ = _compare(root, broker, collecting=judged)[1]
    except Exception as lost:  # noqa: BLE001 - fail safe: a line not read is not as found; said
        return f"; the line could not be read again: {lost!r}"
    return f"; the book is not the broker's on {line.symbol}" * (line.symbol in differ)


def _settle(root: Path, broker: Broker) -> None:
    """A DESK THAT DIED MID-SEND left its note (_place) and perhaps an order working, to fill
    behind a gate that counts the book alone: before any send they go. Kill switch on: waits."""
    if (going := root / GOING).exists() and killed(root) is None:
        cancel_all(root, broker, datetime.now(UTC).date())
        going.unlink()


def _unless_stopped(root: Path, order: Order | Sale) -> None:
    """Refuse the order while the kill switch is on, and a buy while a halt is in force."""
    _unless_killed(root, order.order_id)
    if isinstance(order, Order) and (halts := halt.in_force(root)):
        said = "; ".join(h.since for h in halts)
        raise Stopped(Blocker.HALT, f"{order.order_id}: not sent, a halt is in force, {said}")


_write = keep  # old name, for other lanes' callers until they move


def strangers(root: Path, broker: Broker) -> tuple[tuple[str, int], ...]:
    """THE POSITIONS THE DESK DID NOT MAKE: each name the broker holds more shares of than
    the book, and those shares (whole ones; a part share is for a hand to look at). Shares the
    desk's own stop rests under at the broker are not listed: selling them too sells twice."""
    covered = Counter[str]()
    for name, shares in broker.stops():
        covered[name] += int(shares)
    more = differences(positions(root), broker.holdings())
    left = ((d.name, int(d.broker) - max(d.book, covered[d.name])) for d in more)
    return tuple((name, shares) for name, shares in left if shares > 0)


def _level_of(kept: Mapping[str, Decimal], known: Sequence[Fill], fill: Fill) -> Decimal | None:
    """The stop level kept as a fill's buy went: a buy's own, a stop's sale its buy's, any other
    sale the line's newest buy's with one kept; None where none is."""
    level = kept.get(f"{fill.order_id.removesuffix('-stop')}-stop")
    if level is not None or fill.quantity > 0:
        return level
    buys = (f for f in reversed(known) if f.quantity > 0 and f.symbol == fill.symbol)
    return next((kept[n] for f in buys if (n := f"{f.order_id}-stop") in kept), None)


def _in_another_unit(root: Path, held: Sequence[Fill], heard: Sequence[Fill]) -> dict[str, str]:
    """Named by order, in his words: the fills new to the ledger whose price is in another unit
    than the stop level kept as the buy went (_level_of), by the store's one rule. Not judged: a
    fill with no level kept, one that is not the desk's own, a version the broker has corrected
    since, a correction that leaves the price as it was. Only the new fills are worked on."""
    seen, had, latest = {f.execution_id for f in held}, _ledger(root), dict[str, Fill]()
    for f in [f for f in heard if f.execution_id not in seen and not is_foreign(f.order_id)]:
        name, version = _revision(f.execution_id)
        before = latest.get(name, had.get(name))
        if before is None or version > _revision(before.execution_id)[1]:
            latest[name] = f
    new = [f for name, f in latest.items() if name not in had or had[name].price != f.price]
    kept, astray = levels(root) if new else {}, dict[str, str]()
    for f in new:
        level = _level_of(kept, (*held, *heard), f)
        if level and _hundredfold(f.price, level):  #: a level of nought tells no unit
            astray[f.order_id] = (
                f"{f.order_id}: the broker told its fill at {f.price}, in another unit than its "
                "order's price (pence for pounds, or pounds for pence); it is booked as told"
            )
    return astray


def _gaps(
    root: Path, held: Iterable[Fill], heard: Iterable[Fill], lines: Iterable[Line], room: Settings
) -> list[Fill]:
    """The stops' sales new to the ledger that lost past the gap limit (orders.gapped)."""
    known = {line.symbol: line for line in lines}
    buys = {f.order_id: f for f in (*held, *heard) if f.quantity > 0}
    seen, gaps = {f.execution_id for f in held}, []
    for sale in (f for f in heard if f.execution_id not in seen and f.quantity < 0):
        buy, line = buy_stopped(buys, sale), known.get(sale.symbol)
        if buy is None or line is None:
            continue
        fx = rate(root, line.currency, buy.day)  #: read before the ledger is written
        stop = stop_under(line, buy.price)
        priced = Order(buy.order_id, line, -sale.quantity, buy.price, fx, stop)
        if gapped(priced, sale.price, room):
            gaps.append(sale)
    return gaps


def collect(
    root: Path,
    broker: Broker,
    lines: Iterable[Line] = (),
    settings: Settings | None = None,
    tell: Tell | None = None,
) -> None:
    """Write in the ledger every fill the broker gives that it lacks. Given the lines and the
    settings, a stop's sale newly read that lost past the gap limit (STP-10, orders.gapped) halts
    buying, once for each, until he lifts it: a gap is held against the limit as it is collected.
    Whoever asks, a fill told in another unit than its order's halts buying too, and is booked as
    told: halted before it is written, so a desk that dies between names it again, never not."""
    held, heard, say = fills(root), tuple(broker.fills()), tell or (lambda *_: None)
    gaps = [] if settings is None else _gaps(root, held, heard, lines, settings)
    astray = _in_another_unit(root, held, heard)
    for why in astray.values():
        halt.call(root, datetime.now(UTC), why, by="send path")
    _record(root, heard)
    for order_id, why in astray.items():
        say(f"unit {order_id}", f"{why}. Buying is halted until he lifts it.")
    for sale in gaps:
        why = halt.gap_why(sale.order_id, sale.price)
        halt.stop(root, broker, datetime.now(UTC), why, by=halt.GAP_CALLER)
        say(f"gap {sale.order_id}", f"{why}. Buying is halted until he lifts it.")
    if astray:  #: last: a broker that cannot be reached leaves every halt called and told
        broker.cancel()


def reconcile(root: Path, broker: Broker) -> tuple[str, ...]:
    """The lines on which the book is not the broker's: shares differ, or the stop is not theirs."""
    return _compare(root, broker)[1]


def _compare(
    root: Path,
    broker: Broker,
    beside: Mapping[str, int] = MappingProxyType({}),
    collecting: Callable[[Path, Broker], None] | None = None,
) -> Reckoning:
    """One reading: the book, the names it is not the broker's on, those whose shares differ, the
    stops that are not the book's. beside is another book's share at the same broker: the holdings
    must be the two added, the stops the desk's alone. Asked fills, stops, holdings in that order,
    so a stop that sells between shows as shares gone. collecting reads the fills (STP-10)."""
    (collecting or collect)(root, broker)
    ours = positions(root)
    stops = differences(ours, broker.stops())
    both = {s: ours.get(s, 0) + beside.get(s, 0) for s in ours.keys() | beside.keys()}
    shares = {d.name for d in differences(both, broker.holdings())}
    return ours, tuple(sorted(shares | {d.name for d in stops})), shares, stops


def reckon(
    root: Path,
    broker: Broker,
    on: date | None = None,
    beside: Mapping[str, int] = MappingProxyType({}),
) -> Reckoning:
    """The book, the lines that differ, those whose shares do, the stops that do: one reading.
    Given a day, its differing lines also name the strangers the desk met on it (adopted): that
    day's book was not the broker's this morning, whatever the sale did. beside: as _compare's."""
    held, differ, unsure, stops = _compare(root, broker, beside)
    return held, tuple(sorted({*differ, *adopted(root, on)})), unsure, stops


def adopted(root: Path, on: date | None) -> set[str]:
    """The lines on which the desk took in a position it did not make, on that day."""
    return {f.symbol for f in fills(root) if f.day == on and f.execution_id.startswith("stranger-")}


def differences(
    held: Mapping[str, int], entries: Iterable[tuple[str, Decimal | int]]
) -> tuple[Difference, ...]:
    """THE BOOK AGAINST A BROKER: the one comparison of its holdings or resting stops (entries:
    name, shares) with the book (held). Shares in two entries are never one line; a name the
    broker omits has no shares, one listed at none is not held. None named: they agree."""
    rows = list(entries)
    places = Counter(name for name, shares in rows if shares)
    rows += [(name, 0) for name in held.keys() - {name for name, _ in rows}]
    return tuple(
        Difference(name, shares, held.get(name, 0))
        for name, shares in sorted(rows)
        if shares != held.get(name, 0) or (shares and places[name] > 1)
    )


STORY = "story.csv"


@dataclass(frozen=True)
class Link:
    """THE ID CHAIN AT DECISION TIME (TRD-11, DQ-08): one decision's signal (strategy, line,
    session), the bar it read, and the send path's answer, under the id its order and fills have."""

    order_id: str
    strategy: str
    symbol: str
    session: date
    bar_day: date
    bar_close: Decimal
    filled: int  #: shares the order filled at once
    asked: int  #: shares its intent was sized to ask for; 0 where it was never sized
    blocker: str  #: what stood in its way; empty when nothing did


SENDING = "SENDING"  #: a chain's blocker from before the send until its answer completes it


def _keep(root: Path, made: Link) -> Link:
    with (root / STORY).open("a", newline="", encoding="utf-8") as out:
        csv.writer(out).writerow(astuple(made))
    return made


def intend(root: Path, order_id: str, signal: tuple[str, str, date], bar: Bar | Candle) -> Link:
    """Keep a decision's chain BEFORE its order is sent (B5), unanswered (SENDING), so a send that
    raises leaves it traceable. The signal: strategy ("stranger" for its sale), symbol, session."""
    day = bar.start.date() if isinstance(bar, Candle) else bar.day
    return _keep(root, Link(order_id, *signal, day, bar.close, 0, 0, SENDING))


def chain(root: Path, made: Link, answer: Sent) -> Link:
    """Complete a kept chain with the send path's answer, on a line after the first."""
    blocker = answer.blocker.name if answer.blocker else ""
    return _keep(root, replace(made, filled=answer.filled, asked=answer.asked, blocker=blocker))


def links(root: Path) -> Iterator[Link]:
    """Every line of the story, oldest first."""
    if (root / STORY).exists():
        with (root / STORY).open(newline="", encoding="utf-8") as kept:
            for r in csv.reader(kept):
                sees, read = date.fromisoformat(r[3]), date.fromisoformat(r[4])
                yield Link(r[0], r[1], r[2], sees, read, Decimal(r[5]), int(r[6]), int(r[7]), r[8])


def chains(root: Path) -> Iterator[Link]:
    """The chains kept, one per order id, in the order first kept, each as last written."""
    yield from {x.order_id: x for x in links(root)}.values()


def reached(root: Path) -> set[str]:
    """The orders that MAY HAVE REACHED THE BROKER: one its door answered, or a send never answered.
    One the desk itself refused at every asking never left it (RB-370)."""
    asked, went = Counter[str](), set[str]()
    for x in links(root):
        asked[x.order_id] += 1 if x.blocker == SENDING else -1
        went |= {x.order_id} if x.blocker in ("", Blocker.BROKER.name) else set()
    return went | {name for name, unanswered in asked.items() if unanswered > 0}
