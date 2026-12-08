"""book - THE LEDGER AND THE BOOK. Fills are written under the broker's own ids; the book is
their sum, and reconciling compares it with the broker's positions. The send path keeps the kill
switch's record, sends nothing while it is on, notes each order, and cancels what a dead desk
left working. Conformance trades are a cost of their own (conformance_cost)."""

from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import astuple, dataclass, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType

from desk import halt
from desk.book_fills import (
    INC,
    Rate,
    RoundTrip,
    Side,
    _rate_owed,
    _unrated,
    attributed,
    conformance_cost,
    currency_gain,
    dealt,
    holders,
    interest,
    kind,
    open_currency_gain,
    owners,
    positions,
    round_trips,
    side,
    summed,
)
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
    rates_kept,
    record_rates,
    retry_id,
    switch,
)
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
    fills,
    found,
    levels,
)
from desk.broker import Broker, Crash, Disconnected, Report
from desk.halt import Blocker, Stopped
from desk.lines import Line
from desk.orders import (
    Order,
    Refused,
    Sale,
    Settings,
    gapped,
    gate,
    stop_under,
    strategy_of,
)
from desk.risk import Exposure, Standing
from desk.store import Bar

#: what moved to desk.book_parts, desk.book_parts2 and desk.book_fills, still given from here
__all__ = (
    "INC",
    "Rate",
    "RoundTrip",
    "Side",
    "_rate_owed",
    "_unrated",
    "attributed",
    "conformance_cost",
    "currency_gain",
    "dealt",
    "holders",
    "interest",
    "kind",
    "open_currency_gain",
    "owners",
    "positions",
    "rates_kept",
    "round_trips",
    "side",
    "summed",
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
class Difference:
    """One entry of a broker's that is not the desk's book."""

    name: str  #: what is held, in the words the book and the broker's entries share
    broker: Decimal | int  #: the shares the broker's entry gives; 0 when it gives no entry
    book: int  #: the shares the desk's book holds of it; 0 when it holds none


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
            gate(order, settings, mine, standing, exposure, moves)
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
        keep(root / STOPS, [LEVELS, *kept.items(), (name, order.stop)])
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
