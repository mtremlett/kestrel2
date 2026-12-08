"""book - THE LEDGER AND THE BOOK. Fills are written under the broker's own ids; the book is
their sum, and reconciling compares it with the broker's positions. The send path keeps the kill
switch's record, sends nothing while it is on, notes each order, and cancels what a dead desk
left working. Conformance trades are a cost of their own (conformance_cost)."""

from __future__ import annotations

import csv
import operator
from collections import Counter, deque
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import astuple, dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from enum import Enum
from itertools import pairwise
from pathlib import Path
from types import MappingProxyType
from typing import TypeVar, cast

from desk import halt
from desk.book_parts import (
    CANCELS,
    RATES,
    SWITCH,
    TURNS,
    Switch,
    cancel_all,
    entry,
    keep,
    killed,
    pounds_per,
    rate,
    record_rates,
    retry_id,
    switch,
)
from desk.book_parts import rates_kept as rates_kept
from desk.book_parts import (
    unless_killed as _unless_killed,
)
from desk.book_parts2 import (
    COLUMNS,
    LEDGER,
    LEVELS,
    STOPS,
    _record,
    _revision,
    adopt,
    at_risk,
    fills,
    found,
    levels,
)
from desk.broker import Broker, Crash, Disconnected, Fill, Report
from desk.halt import Blocker, Stopped
from desk.lines import Line
from desk.orders import (
    Charges,
    Order,
    Refused,
    Sale,
    Settings,
    charges,
    gapped,
    gate,
    is_zoo,
    leg_of,
    stop_under,
    strategy_of,
)
from desk.risk import Exposure, Standing
from desk.store import Bar

#: what moved to desk.book_parts and desk.book_parts2 and is still given from here, for the callers
__all__ = (
    "COLUMNS",
    "LEDGER",
    "LEVELS",
    "RATES",
    "STOPS",
    "SWITCH",
    "TURNS",
    "Switch",
    "CANCELS",
    "cancel_all",
    "_record",
    "_revision",
    "adopt",
    "fills",
    "found",
    "keep",
    "killed",
    "levels",
    "pounds_per",
    "rate",
    "record_rates",
    "switch",
)
T = TypeVar("T")
GOING = "going.csv"  #: the order at the broker's door, until the desk has its answer


def turn(root: Path, to: Switch, at: datetime, why: str) -> None:
    """Write on the kill switch's record what happened to it, when (UTC), and why."""
    record = (*switch(root), entry(at, to, why))
    keep(root / SWITCH, [TURNS, *((t.isoformat(), s.value, w) for t, s, w in record)])


class Alarm(Exception):
    """The broker's place failed in a way the desk does not know: the kill switch is on."""


@dataclass(frozen=True)
class Sent:
    order_id: str
    filled: int
    reason: str | None  #: why it did not fill completely; None only when it did
    blocker: Blocker | None = None  #: what stood in its way: named with the reason, or neither
    asked: int = 0  #: the shares its order asked for once sized; 0 where it never was

    def __post_init__(self) -> None:
        if (self.reason is None) != (self.blocker is None):
            raise ValueError(f"{self.order_id}: {self.reason!r} with the blocker {self.blocker}")


@dataclass(frozen=True)
class RoundTrip:
    buy: Fill
    sell: Fill
    gross: Decimal  #: pounds, before costs
    costs: Charges  #: pounds, every cost of both legs, line by line
    profit: Decimal  #: pounds, gross less every cost


@dataclass(frozen=True)
class Difference:
    """One entry of a broker's that is not the desk's book."""

    name: str  #: what is held, in the words the book and the broker's entries share
    broker: Decimal | int  #: the shares the broker's entry gives; 0 when it gives no entry
    book: int  #: the shares the desk's book holds of it; 0 when it holds none


Tell = Callable[[str, str], None]  #: the door to his phone: a message's name, then its words
Reckoning = tuple[dict[str, int], tuple[str, ...], set[str], tuple[Difference, ...]]


INC = "inc_"  #: the front of every incubating rule's strategy name: its own side of the book


def kind(order_id: str) -> str:
    """The side of the book an order, or the stop it left, belongs to: the zoo's (orders.is_zoo),
    the incubation's (its strategy part begins INC) or the desk's own."""
    if is_zoo(order_id):
        return "zoo"
    return "inc" if order_id.split("-")[1:2] and order_id.split("-")[1].startswith(INC) else "desk"


class Side(Enum):
    """WHOSE A FILL OR HOLDING IS, decided once, from the order id (his 22 Nov ruling): the zoo's
    (orders.is_zoo), an INCUBATE rule's (kind), or the desk's own."""

    DESK = "desk"
    ZOO = "zoo"
    INC = "inc"


def side_of(order_id: str) -> Side:
    """The side an order, a fill or the stop it left falls on."""
    return Side(kind(order_id))


_Held = tuple[dict[str, Side], Counter[tuple[str, Side]], list[tuple[Fill, Side]]]


def _hold(state: _Held, new: Sequence[Fill]) -> _Held:
    """The holders' state carried on over fills: each line's side, each side's own shares of it (a
    fill's by its id, a stop's sale by its buy's; a sale past its side's shares takes the others',
    as go flat's), and each fill's side."""
    held, shares, out = state
    for f in new:
        if f.quantity > 0 and sum(shares[f.symbol, s] for s in Side) <= 0:
            held[f.symbol] = side_of(f.order_id)
        own, left = side_of(f.order_id), -f.quantity
        for s in sorted(Side, key=lambda s: s is not own) if left > 0 else ():
            took = min(left, max(shares[f.symbol, s], 0))
            shares[f.symbol, s], left = shares[f.symbol, s] - took, left - took
        shares[f.symbol, own] -= left  #: a buy's shares, or a sale past every side's on its own
        out.append((f, held.setdefault(f.symbol, Side.DESK)))
    return state


def holders(root: Path) -> Sequence[tuple[Fill, Side]]:
    """Each fill of the ledger with the side that held its line: a buy's own, and a sale's (the
    zoo's yield, go flat, a stop) that of the line's last buy before it, so a side's cash and
    its holdings' worth always split by one key. Only a buy that opens a line sets its side: shares
    adopted onto a held line (a stranger's) stay its holder's; a line with no buy is the desk's.
    Carried on over the fills new since the last asking, never read again from the first."""
    return _holding(root)[2]


def _holding(root: Path) -> _Held:
    """The holders' state over the whole ledger (_hold), carried on from its last asking."""
    return _summed(("holders", root), fills(root), lambda f: _hold(({}, Counter(), []), f), _hold)


def owners(root: Path, upto: date = date.max, counted: int | None = None) -> dict[str, Side]:
    """The side of each line, by the last buy's among the fills dated by upto (the first counted
    of them, if given)."""
    seen = [(f, s) for f, s in holders(root) if f.day <= upto][:counted]
    return {f.symbol: s for f, s in seen}


def side(root: Path, held: Mapping[str, int], order_id: str) -> dict[str, int]:
    """THREE SIDES STAND APART (his 22 Nov ruling, the zoo; incubation): of the lines held, those of
    the order's own side (kind), each its side's own shares (_hold), so a line the desk and the zoo
    both hold counts apart on each; shares held that no fill gives a side are the desk's. The gate
    counts a buy's holdings and room by it; a sale (its rule's, a stop's or go flat's) meets the
    whole book, so every share can be sold."""
    own, shares = side_of(order_id), _holding(root)[1]
    unowned = {s: n - sum(shares[s, on] for on in Side) for s, n in held.items()}
    mine = {s: shares[s, own] + (unowned[s] if own is Side.DESK else 0) for s in held}
    return {symbol: n for symbol, n in mine.items() if n > 0}


def send(
    root: Path,
    broker: Broker,
    order: Order | Sale,
    settings: Settings,
    tell: Tell | None = None,
    standing: Standing | None = None,
    exposure: Exposure | None = None,
    moves: Mapping[str, tuple[float, ...]] | None = None,
) -> Sent:
    """Ask the broker what it did with the order's id, so a desk that restarts never sends it
    twice; if it never received it, gate it and send it. Fills are recorded, a buy's stop rests
    at the broker. A line the book is not the broker's on is not bought, and sells only if
    its shares agree; every other line trades. Kill switch on: nothing is sent; a halt: no buy.
    Every refusal names its blocker (Stopped), as does a short answer. A place that fails
    unknown pulls the kill switch (Alarm); one that disagrees halts buying and is told (tell).
    Given the book's standing the gate also refuses a buy past a loss limit or the day's new
    lines, and, given the pounds controlled per underlying (exposure), one past its market's cap,
    and given the daily returns of the line and the lines held (moves), one correlated with a
    held line past the cap (orders.gate)."""
    _settle(root, broker)
    report = broker.report(order.order_id)
    if again := retry_id(root, order.order_id, report, datetime.now(UTC).date()):
        order, report = replace(order, order_id=again), broker.report(again)  #: once, same gate
    if report is None:
        _unless_stopped(root, order)
        held, differ, unsure, _ = _compare(root, broker)
        sale = isinstance(order, Sale)
        if order.line.symbol in (unsure if sale else differ):  #: one line never stops the others
            words = f"{order.order_id}: not sent, the book is not the broker's on {list(differ)}"
            raise Stopped(Blocker.BOOK, words)
        try:
            mine = held if isinstance(order, Sale) else side(root, held, order.order_id)
            risked = at_risk(root, mine, order, kind)
            gate(order, settings, mine, standing, exposure, moves, None, risked)
        except Refused as refused:
            raise Stopped(Blocker.GATE, str(refused)) from refused
        _unless_stopped(root, order)  #: read again, at the last moment before it goes
        try:
            report = _place(root, broker, order, tell)
        except Disconnected as lost:  #: never received: stated, and sent again next time
            return Sent(order.order_id, 0, str(lost), Blocker.BROKER)
    collect(root, broker, (order.line,), settings, tell)  #: a stop sold on its buy's day: no answer
    filled, short = sum(abs(f.quantity) for f in report.fills), report.reason is not None
    return Sent(order.order_id, filled, report.reason, Blocker.BROKER if short else None)


def _place(root: Path, broker: Broker, order: Order | Sale, tell: Tell | None) -> Report:
    """The order goes to the broker, the desk's note of it kept until it has the last answer."""
    going = root / GOING
    name, kept = f"{order.order_id}-stop", levels(root)  #: the broker may lose a buy's stop
    if isinstance(order, Order) and name not in kept:
        fx = (f"{order.order_id}-fx", order.fx)  #: its rate, for its pounds at risk (at_risk)
        keep(root / STOPS, [LEVELS, *kept.items(), (name, order.stop), fx])
    keep(going, [(order.order_id,)])
    try:
        report = broker.place(order)
    except Refused:
        going.unlink()
        raise
    except Disconnected:  #: whether the broker received it is unknown: the note stays for _settle
        raise
    except Crash:
        raise
    except Exception as error:  # noqa: BLE001 - unknown: the desk does not guess; _disagreed alarms
        report = _disagreed(root, broker, order, error, tell)
    going.unlink()
    return report


def _disagreed(
    root: Path, broker: Broker, order: Order | Sale, error: Exception, tell: Tell | None
) -> Report:
    """THE BROKER'S WORD, FILLS AND ACCOUNT DO NOT AGREE after the order has gone (R-PAPER-11,
    Unprotected): buying is halted until he lifts it, he is told (tell), and the broker's report
    is given, so the order is never sent again. With no one to tell, the line is read once more:
    the book the broker's on it, every share under its stop, the disagreement is the caller's
    finding, raised, the switch left off (one line never stops the rest). Else, or a place failed
    unknown (an order the broker may hold), the kill switch is pulled, Alarm raised."""
    from desk import placing  # noqa: PLC0415 - placing reaches book through paper: a load cycle

    disagrees = isinstance(error, placing.Unprotected)
    unread = _unfound(root, broker, order.line) if disagrees and tell is None else ""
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


def _unfound(root: Path, broker: Broker, line: Line) -> str:
    """Why the line is not found as the book has it: nothing ("") only when a read that COMPLETED
    finds the book the broker's on it, every share under its stop. A read that cannot finish is
    said, never taken as agreement (fail safe, B1): the switch is then pulled."""
    try:
        differ = reconcile(root, broker)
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


def collect(
    root: Path,
    broker: Broker,
    lines: Iterable[Line] = (),
    settings: Settings | None = None,
    tell: Tell | None = None,
) -> None:
    """Write in the ledger every fill the broker gives that it lacks. Given the lines and the
    settings, a stop's sale newly read that lost past the gap limit (STP-10, orders.gapped) halts
    buying, once for each, until he lifts it: a gap is held against the limit as it is collected."""
    held, told = fills(root), broker.fills()
    known = {line.symbol: line for line in lines}
    buys = {f.order_id: f for f in (*held, *told) if f.quantity > 0}
    seen, gaps = {f.execution_id for f in held}, []
    for sale in (f for f in told if f.execution_id not in seen and f.quantity < 0):
        buy, line = buys.get(sale.order_id.removesuffix("-stop")), known.get(sale.symbol)
        if settings is None or buy is None or line is None:
            continue
        priced = Order(
            buy.order_id,
            line,
            -sale.quantity,
            buy.price,
            rate(root, line.currency, buy.day),  #: read before the ledger is written
            stop_under(line, buy.price),
        )
        if gapped(priced, sale.price, settings):
            gaps.append(sale)
    _record(root, told)
    for sale in gaps:
        why = f"{sale.order_id}: the stop sold at {sale.price}, a gap past the loss limit"
        halt.stop(root, broker, datetime.now(UTC), why, by="gap")
        if tell:
            tell(f"gap {sale.order_id}", f"{why}. Buying is halted until he lifts it.")


def reconcile(root: Path, broker: Broker) -> tuple[str, ...]:
    """The lines on which the book is not the broker's: shares differ, or the stop is not theirs."""
    return _compare(root, broker)[1]


def _compare(
    root: Path, broker: Broker, beside: Mapping[str, int] = MappingProxyType({})
) -> Reckoning:
    """One reading: the book, the names it is not the broker's on, those whose shares differ,
    the stops that are not the book's. beside is another book's share at the same broker
    (conformance's): the holdings must be the two added, the stops the desk's alone.
    The broker is asked fills, stops, holdings in that order,
    so a stop that sells between the last two shows as shares gone, never still there."""
    collect(root, broker)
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
    day's book was not the broker's this morning, whatever the sale did.
    beside is another book's holdings (_compare)."""
    held, differ, unsure, stops = _compare(root, broker, beside)
    return held, tuple(sorted({*differ, *adopted(root, on)})), unsure, stops


def adopted(root: Path, on: date | None) -> set[str]:
    """The lines on which the desk took in a position it did not make, on that day."""
    return {f.symbol for f in fills(root) if f.day == on and f.execution_id.startswith("stranger-")}


def differences(
    held: Mapping[str, int], entries: Iterable[tuple[str, Decimal | int]]
) -> tuple[Difference, ...]:
    """THE BOOK AGAINST A BROKER: the one comparison of its holdings or resting stops. held is
    the book; entries are the broker's (name, shares), which must be the book's own: shares in
    two entries are never one line. A name the book holds and the broker omits has no shares;
    one listed at none is not held. None named: they agree."""
    rows = list(entries)
    places = Counter(name for name, shares in rows if shares)
    rows += [(name, 0) for name in held.keys() - {name for name, _ in rows}]
    return tuple(
        Difference(name, shares, held.get(name, 0))
        for name, shares in sorted(rows)
        if shares != held.get(name, 0) or (shares and places[name] > 1)
    )


def positions(root: Path, upto: date = date.max, *, counted: int | None = None) -> dict[str, int]:
    """What the desk holds, or held at a day's end: its ledger's fills added up, line by line;
    given counted, only the first of those dated by the day (what a record then counted)."""
    held: dict[str, int] = {}
    for fill in [f for f in fills(root) if f.day <= upto][:counted]:
        held[fill.symbol] = held.get(fill.symbol, 0) + fill.quantity
    if short := sorted(symbol for symbol, shares in held.items() if shares < 0):
        raise ValueError(f"the ledger sells more than it bought of {short}: the desk is long only")
    return {symbol: shares for symbol, shares in sorted(held.items()) if shares}


def dealt(
    root: Path, lines: Iterable[Line], day: date, last: date, counted: int, only: Side | None = None
) -> tuple[Decimal, Charges]:
    """A DAY'S DEALING, in pounds: sales less buys and every cost of the fills its record is the
    first to count: those dated after the last record's day, and any that came late; of one
    side's fills alone if only names it."""
    pounds, ledger = _priced(root, lines), fills(root)
    old = [fill for fill in ledger if fill.day <= last]
    if len(old) < counted:
        raise ValueError(f"the ledger holds {len(old)} fills by {last}, fewer than the {counted}")
    fresh = old[counted:] + [fill for fill in ledger if last < fill.day <= day]
    held = {f.execution_id: s for f, s in holders(root)}
    mine = [f for f in fresh if only is None or held[f.execution_id] is only]
    return _moved(pounds, mine, Decimal(0), Charges(*(Decimal(0),) * 5))


def _moved(
    pounds: Callable[[Fill, int], tuple[Decimal, Charges] | None],
    ledger: Iterable[Fill],
    cash: Decimal,
    costs: Charges,
) -> tuple[Decimal, Charges]:
    """The fills' sales less buys and every cost, in pounds, added to cash and costs so far; a
    fill owed its rate is left out (_rate_owed names it), never priced at a guess."""
    for fill in ledger:
        if (priced := pounds(fill, abs(fill.quantity))) is None:
            continue
        value, fee = priced
        cash, costs = cash + (value if fill.quantity < 0 else -value), costs + fee
    return cash, costs


def _priced(
    root: Path, lines: Iterable[Line], ledger: Iterable[Fill] | None = None
) -> Callable[[Fill, int], tuple[Decimal, Charges] | None]:
    """How the ledger's fills are priced in pounds: at the day's kept rate, by the cost model;
    None for a fill on a day with no rate kept (owed, 7 Dec: it never stops the book); a fill of a
    line the desk was not given, of the ledger's or of those named, is refused."""
    known, rates = {line.symbol: line for line in lines}, rates_kept(root)
    asked = fills(root) if ledger is None else ledger
    if unknown := sorted({fill.symbol for fill in asked} - set(known)):
        raise ValueError(f"the ledger trades lines the desk was not given: {unknown}")

    def pounds(fill: Fill, shares: int) -> tuple[Decimal, Charges] | None:
        """The fill's value and its share of the fill's costs, both for shares, in pounds."""
        line = known[fill.symbol]
        if (fx := rates.get((fill.day, line.currency))) is None:
            return None
        leg, whole = leg_of(fill.order_id, fill.quantity), abs(fill.quantity)
        fee = charges(line, leg, whole, fill.price, fx).part(shares, whole)
        return fill.price * shares * fx, fee

    return pounds


def _unrated(root: Path, lines: Iterable[Line]) -> frozenset[tuple[date, str]]:
    """The (day, currency) pairs the ledger's fills stand on with no rate kept: a sum carried on
    is stamped with them, so a rate kept later has it summed afresh, and only then."""
    money, rates = {line.symbol: line.currency for line in lines}, rates_kept(root)
    stood = {(f.day, money[f.symbol]) for f in fills(root) if f.symbol in money}
    return frozenset(stood - rates.keys())


def _rate_owed(root: Path, lines: Iterable[Line]) -> tuple[str, ...]:
    """The execution ids of the fills on a day with no rate kept for their currency: booked in
    their own currency and priced the day its rate is kept; every other fill is counted."""
    pounds = _priced(root, lines)
    return tuple(f.execution_id for f in fills(root) if pounds(f, abs(f.quantity)) is None)


#: EACH SUM OVER THE LEDGER as it was last asked, by its kind and terms, for the asking desk alone
#: (27 Nov: a SimCity day priced every fill again for the round trips and the interest, so its
#: work grew with the fills behind it). A ledger that begins with the very fills of the last
#: (read_once grows it by its new fills alone) is summed on from there; any other afresh.
_SUMS: dict[tuple[object, ...], tuple[tuple[Fill, ...], object]] = {}


def _summed(
    key: tuple[object, ...],
    ledger: tuple[Fill, ...],
    fresh: Callable[[tuple[Fill, ...]], T],
    more: Callable[[T, Sequence[Fill]], T | None],
) -> T:
    """The sum under key (its kind, the desk, its terms) carried on over the fills since its last
    asking by more, or afresh where more cannot (None) or the ledger is not the last one grown.
    None is kept while it sums, so one that raises leaves none half-done; another desk's go."""
    for other in [k for k in _SUMS if k[1] != key[1]]:
        del _SUMS[other]
    seen, total = _SUMS.pop(key, None), None
    if seen and len(seen[0]) <= len(ledger) and all(map(operator.is_, seen[0], ledger)):
        total = more(cast(T, seen[1]), ledger[len(seen[0]) :])
    total = fresh(ledger) if total is None else total
    _SUMS[key] = (ledger, total)
    return total


def conformance_cost(root: Path, lines: Iterable[Line]) -> Decimal:
    """THE CONFORMANCE COST, apart from the desk's profit: the ledger's money moved, less costs."""
    moved, costs = dealt(root, lines, date.max, date.min, 0)
    return moved - costs.total


Lots = dict[str, deque[tuple[Fill, int]]]


def round_trips(root: Path, lines: Iterable[Line]) -> tuple[RoundTrip, ...]:
    """Each sale matched with the buys it closes, oldest first, in pounds after every cost; the
    matching carried on from the last asking over the fills since (_summed)."""
    known = tuple(lines)

    def more(
        made: tuple[Lots, list[RoundTrip]], ledger: Sequence[Fill]
    ) -> tuple[Lots, list[RoundTrip]]:
        opened, trips = made
        pounds = _priced(root, known, ledger)
        for fill in ledger:
            lots = opened.setdefault(fill.symbol, deque())
            if fill.quantity > 0:
                lots.append((fill, fill.quantity))
            left = -fill.quantity
            while left > 0:
                buy, open_shares = lots.popleft()
                shares = min(open_shares, left)
                if open_shares > shares:
                    lots.appendleft((buy, open_shares - shares))
                left -= shares
                if (paid_for := pounds(buy, shares)) is None or (
                    sold_for := pounds(fill, shares)
                ) is None:
                    continue  #: a leg owed its rate: no trip until it is kept (_rate_owed)
                (paid, bought), (got, sold) = paid_for, sold_for
                gross, costs = got - paid, bought + sold
                bought_leg, sold_leg = (
                    replace(buy, quantity=shares),
                    replace(fill, quantity=-shares),
                )
                trips.append(RoundTrip(bought_leg, sold_leg, gross, costs, gross - costs.total))
        return opened, trips

    def fresh(ledger: tuple[Fill, ...]) -> tuple[Lots, list[RoundTrip]]:
        return more((Lots(), list[RoundTrip]()), ledger)

    return tuple(
        _summed(("trips", root, known, _unrated(root, known)), fills(root), fresh, more)[1]
    )


Rate = Callable[[str, date], Decimal]


def currency_gain(lines: Iterable[Line], trips: Iterable[RoundTrip], rate: Rate) -> Decimal:
    """CURRENCY APART FROM TRADING (BIC-04): the pounds the trips gained or lost because the
    currency moved between the buy's day and the sale's: shares sold times the sale's price
    times the change in the caller's rate. A trip's gross less this is its trading profit."""
    currency = {line.symbol: line.currency for line in lines}
    return sum(
        (
            -t.sell.quantity
            * t.sell.price
            * (rate(currency[t.sell.symbol], t.sell.day) - rate(currency[t.buy.symbol], t.buy.day))
            for t in trips
        ),
        Decimal(0),
    )


def open_currency_gain(
    root: Path, lines: Iterable[Line], prices: Mapping[str, Decimal], day: date, rate: Rate
) -> Decimal:
    """CURRENCY ON OPEN HOLDINGS (BIC-04): what the shares still held, the newest buys (sales
    close the oldest), have gained or lost at today's price from the currency's move since the
    buy's day, apart from the price's own."""
    money, total, ledger = {x.symbol: x.currency for x in lines}, Decimal(0), fills(root)
    for symbol, held in positions(root, day).items():
        for buy in (f for f in reversed(ledger) if f.symbol == symbol and f.quantity > 0):
            shares, held = min(held, buy.quantity), held - min(held, buy.quantity)
            move = rate(money[symbol], day) - rate(money[symbol], buy.day)
            total += shares * prices[symbol] * move
    return total


@dataclass(frozen=True)
class _Earned:
    """The interest summed to a day's end (last), the cash and costs the day ended with, and the
    fills dated after it, by day, still to be taken in."""

    last: date
    cash: Decimal
    costs: Charges
    total: Decimal
    due: Mapping[date, tuple[Fill, ...]]


def interest(
    root: Path, lines: Iterable[Line], capital: Decimal, annual: Decimal, first: date, last: date
) -> Decimal:
    """INTEREST ON IDLE CASH (BIC-03): each day from first to last, the capital less what the
    ledger has spent by its end (costs too), if positive, earns annual / 365 of itself. The days
    from one fill's day to the next hold the same cash, so their day's earning is found once and
    added for each, the very sum a day at a time gives. Asked again for a later last, the sum is
    carried on from the last asking (_summed), the same earnings added in the same order, while
    the fills since are dated after the days summed (27 Nov: SimCity asks every day)."""
    known = tuple(lines)

    def more(was: _Earned, ledger: Sequence[Fill]) -> _Earned | None:
        if last < was.last or any(fill.day <= was.last for fill in ledger):
            return None  #: an earlier day asked, or a fill dated in the days summed: afresh
        due = {day: list(dated) for day, dated in was.due.items()}
        for fill in ledger:
            due.setdefault(fill.day, []).append(fill)
        pounds, start, end = (
            _priced(root, known, ledger),
            was.last + timedelta(days=1),
            last + timedelta(days=1),
        )
        cash, costs, total = was.cash, was.costs, was.total
        turns = [start, *sorted(d for d in due if start < d <= last), end] if start < end else []
        for day, until in pairwise(turns):
            cash, costs = _moved(pounds, due.pop(day, ()), cash, costs)
            earned = max(capital + cash - costs.total, Decimal(0)) * annual / 365
            for _ in range((until - day).days):
                total += earned
        kept = {day: tuple(dated) for day, dated in due.items()}
        return _Earned(max(last, was.last), cash, costs, total, kept)

    def fresh(ledger: tuple[Fill, ...]) -> _Earned:
        """From the day before first, with the cash the fills before it left, by their days."""
        before = sorted((f for f in ledger if f.day < first), key=lambda f: f.day)
        cash, costs = _moved(_priced(root, known, before), before, Decimal(0), _NONE)
        begun = _Earned(first - timedelta(days=1), cash, costs, Decimal(0), {})
        due = [f for f in ledger if f.day >= first]
        if (summed := more(begun, due)) is not None:
            return summed
        return replace(begun, due={f.day: tuple(g for g in due if g.day == f.day) for f in due})

    key = ("interest", root, known, capital, annual, first, _unrated(root, known))
    return _summed(key, fills(root), fresh, more).total


_NONE = Charges(*(Decimal(0),) * 5)


def attributed(
    trips: Iterable[RoundTrip], by: Callable[[RoundTrip], object]
) -> dict[object, Decimal]:
    """THE PROFIT TOLD APART (TRD-12): pounds after every cost summed under what the key says of a
    trip: its strategy (the buy's order id), its line, the days it was held, its costs."""
    total: dict[object, Decimal] = {}
    for trip in trips:
        total[by(trip)] = total.get(by(trip), Decimal(0)) + trip.profit
    return total


@dataclass(frozen=True)
class Story:
    """A TRADE'S WHOLE STORY (TRD-11, DQ-08): the trip, its signal's strategy and session, read
    from the buy's order id, and the bar that signal read: the line's last bar before the buy."""

    strategy: str
    bar: Bar
    trip: RoundTrip
    held: int  #: calendar days from the buy to the sale


def told(trips: Iterable[RoundTrip], archive: Mapping[Line, Sequence[Bar]]) -> tuple[Story, ...]:
    """Each trip's story, in the ledger's order; a buy whose line has no earlier bar is refused."""
    bars, stories = {line.symbol: days for line, days in archive.items()}, []
    for trip in trips:
        buy = trip.buy
        if not (read := [bar for bar in bars.get(buy.symbol, ()) if bar.day < buy.day]):
            raise ValueError(f"{buy.order_id}: {buy.symbol} has no bar before {buy.day}")
        held = (trip.sell.day - buy.day).days
        stories.append(Story(strategy_of(buy.order_id), read[-1], trip, held))
    return tuple(stories)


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


def intend(root: Path, order_id: str, signal: tuple[str, str, date], bar: Bar) -> Link:
    """Keep a decision's chain BEFORE its order is sent (B5), still unanswered (SENDING), so a
    send that raises leaves the order traceable. The signal: strategy, symbol, session; a
    stranger's sale has the strategy "stranger"."""
    return _keep(root, Link(order_id, *signal, bar.day, bar.close, 0, 0, SENDING))


def chain(root: Path, made: Link, answer: Sent) -> Link:
    """Complete a kept chain with the send path's answer, on a line after the first."""
    blocker = answer.blocker.name if answer.blocker else ""
    return _keep(root, replace(made, filled=answer.filled, asked=answer.asked, blocker=blocker))


def chains(root: Path) -> Iterator[Link]:
    """The chains kept, one per order id, in the order first kept, each as last written."""
    if not (root / STORY).exists():
        return
    last: dict[str, Link] = {}
    with (root / STORY).open(newline="", encoding="utf-8") as kept:
        for r in csv.reader(kept):
            sees, read = date.fromisoformat(r[3]), date.fromisoformat(r[4])
            last[r[0]] = Link(
                r[0], r[1], r[2], sees, read, Decimal(r[5]), int(r[6]), int(r[7]), r[8]
            )
    yield from last.values()
