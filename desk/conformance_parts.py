"""conformance_parts - the steps of a conformance run at ONE broker, and the pretend broker's run
of them: the plan's orders, each step, the account put back (split from desk/conformance.py,
R-RUNNER-234; that module imports what is here and is the command)."""

from __future__ import annotations

import csv
import random
import re
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol, cast

from desk import bar_rounds, book, day, keeper, listing, order_times, paper, venues
from desk import bars as hot_bars
from desk.book_parts2 import swap
from desk.broker import Broker, Crash, Disconnected, Fill, Pretend, Restopping
from desk.command import CAPITAL
from desk.command import ROOT as DESK
from desk.conformance_tape import ROTA_FROM
from desk.halt import Blocker, Stopped
from desk.lines import LINES, REFERENCE, Line
from desk.orders import Aged, Order, Refused, Sale, Settings, _stale, order_id_of, size
from desk.placing_parts import OVER, cancel
from desk.running_notes import DAY
from desk.store import Bar
from desk.strategy import Action, Decision


def known() -> tuple[Line, ...]:
    """Every line a run may name: the desk's own and the reference ones it may never buy."""
    return (*LINES, *(x for x in REFERENCE if x not in LINES))


TRIGGER = "the stop triggered"  #: the step whose real side is IBKR's own stop firing
BOUGHT = "a second market buy, for the stop to sell"  #: its real fill is the pretend's too
FAILED, UNTRIED = "FAILED, ", "not tried: an earlier step failed"
SKIPPED = "SKIPPED, the link dropped: "  #: a step cut short by link news
NO_FILL, NO_FILL_UNTRIED = "no fill", "not tried: no fill"  #: a buy left unfilled, its sale
FIRST, SALE = "a market buy at the open, its stop resting", "a sale, the stop cancelled first"
ZOO, MOVED = "a zoo buy under its stop", "its stop moved, then the share sold"
UNFILLED_LIMIT = "a limit that cannot fill, cancelled and seen gone"  #: slot 4
RESTORED = "a stop gone missing, put back by the desk's own recovery"
NEEDS = {
    RESTORED: FIRST,
    SALE: FIRST,
    MOVED: ZOO,
    TRIGGER: BOUGHT,
}  #: each step, and the buy whose fill it needs
ROOM = Settings(CAPITAL)  #: the desk's one capital sizes the orders, as on its own day
NOT_SIZED = (Decimal(1), Decimal(1))  #: the gate refuses before a price is used
Fall = Callable[[Order], str | None]  #: the market made to reach a buy's stop: what it found
SILENCE_AT = " (the broker did not answer in time; the question was '{}', on {})"
#: said when the last sale went unanswered after the stops were cancelled
BARE = "STAND UNDER NO STOP"
PUT_BACK = "nothing to put back"  #: what the last step answers when it found the account as it was

DEFAULT_DRAW: tuple[int, ...] = (0, 1, 1, 1, 2, 2, 3, 3)  #: the refusal, each buy and its step
CANCEL_DRAW = (*DEFAULT_DRAW[:-2], 4, 3, 3)  #: from ROTA_FROM the limit is cancelled too (RB-1115)


@dataclass(frozen=True)
class Plan:
    """A run's orders, each dated the session before today, made before any is sent."""

    today: date
    refusal: Decision  #: a buy of a line no retail customer may buy: the gate refuses it
    first: Order  #: one share of the line
    sale: Sale  #: of that share
    second: Order  #: one more share of the line, its stop made to sell it
    stamp: str  #: the run's own minute: an id told apart from every earlier run's of the day
    zoo: Order  #: one share of the line, a zoo rule's buy (IDTL, 4 Dec): its stop is restopped
    zoo_sale: Sale  #: of that share, once its stop is moved
    draw: tuple[int, ...] = DEFAULT_DRAW  #: the chain each slot takes its next step from
    moves: int = 1  #: how many times the zoo buy's stop is moved before its share is sold
    rest: Order | None = None  #: a seed's one-share limit buy priced to never fill, then cancelled
    rates: Mapping[str, Decimal] = field(default_factory=dict)  #: pounds per unit it was sized with


#: seconds between two reads of the store for a newer price, and the most a run waits in all: one
#: round of the desk's watch, and less than the minutes before a desk round in which
#: no run begins (conformance_tape.LEAD), so its waiting alone never carries a run into one
POLL, PATIENCE = 5, 300


@dataclass
class Fresh:
    """How old a run's prices are (RB-888): the run's clock, what lets seconds pass, the store's
    home, and the seconds the run may still wait, its later buys out of the same ones."""

    clock: Callable[[], datetime]
    wait: Callable[[float], None]
    home: Path
    left: int = PATIENCE

    def read(self, line: Line) -> tuple[Decimal, Aged]:
        """The line's price now and its age, as the desk's rounds read them: never a bar forming."""
        now = self.clock()
        prices, ages = bar_rounds._live(self.home / keeper.HOT, [line], now)
        if line.symbol not in prices:
            raise Unpriced(f"{line.symbol}: the store holds no price of today, {now.date()}")
        return prices[line.symbol], ages[line.symbol]

    def waited(self, line: Line) -> bool:
        """Returns once the line's price is one the gate takes, or no waiting time is left, and
        whether it waited at all."""
        before = self.left
        while self.left > 0 and _old(line, self.read(line)[1]):
            self.wait(POLL)
            self.left -= POLL
        return self.left < before

    def priced(self, order: Order) -> Order:
        """The buy on the store's price of this moment, told its age; its stop is the plan's."""
        price, aged = self.read(order.line)
        limit = None if order.limit is None else _never(price)
        return replace(order, market=price, aged=aged, limit=limit)


def _old(line: Line, aged: Aged | None) -> str | None:
    """The gate's own words (orders._stale) for a price it would call stale, else None."""
    return _stale(Sale("a buy of the run", line, 1), *(aged or (None, None)))


def _never(price: Decimal) -> Decimal:
    """Half the market: a buy's limit there cannot fill."""
    return (price / 2).quantize(Decimal("0.01"))


@dataclass(frozen=True)
class Side:
    """One broker a run trades at, on a record of its own, and its two doors."""

    root: Path
    broker: Broker
    check: Callable[[], Sequence[str] | None]  #: the day's check, run now: what it names
    fall: Fall
    out: frozenset[str] = frozenset()  #: lines sat out: a leftover whose sale went unfilled
    door: paper.Door | None = None  #: whom a listing is asked as
    fresh: Fresh | None = None  #: none (the pretend's run, a drill): a buy goes as it was planned


class Recovering(Restopping, Protocol):
    """A broker that rests a lost stop again, as the desk's own recovery does."""

    def put_stop_back(self, symbol: str, level: Decimal, zoo: bool = False, *, ref: str) -> None:
        """Rest the side's stop again at level, under ref, for the shares it holds with none."""


class Unsettled(Exception):
    """An order of an earlier run's is still working at the broker after its cancel."""


#: the one-share sale (2), the zoo's (5), settling (8), clear-up (9)
SALE_ID = re.compile(r"conf[2589]")
RUN_OF = re.compile(r"(\d{8})-\w*?conf\d([a-z]+\d+)-")  #: a run's own day and stamp in an order id


ONE_SHARE_BUY = re.compile(r"(?:zoo_)?conf[14]")  #: the steps that buy one share


def _died_buying(rows: list[dict[str, str]], symbol: str, today: date) -> list[Fill]:
    """The one share of a run whose trail ends, for the line, on a one-share buy the broker
    accepted and never told filled: booked as that buy's, at an unknown price (0)."""
    last = [r for r in rows if "conf" in r["order_id"] and r["order_id"].endswith(f"-{symbol}")]
    if not last or last[-1]["event"] not in ("sent", "accepted"):
        return []
    order = last[-1]["order_id"]
    if not ONE_SHARE_BUY.search(order) or any(
        r["order_id"] == order and r["event"] == "fill" for r in rows
    ):
        return []
    return [Fill(f"kept-{order}-0", order, symbol, 1, Decimal(0), today)]


def _kept_fills(root: Path, symbol: str, today: date) -> list[Fill]:
    """The fills of a conformance buy of the line in the run's saved record (order_times.csv), at
    an unknown price (0), for a run that died before its book was written. An order the book has
    a fill of explains nothing more: its stop's sale is never in the trail."""
    path = root / order_times.TIMES
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as src:
        every = list(csv.DictReader(src))
    written = {f.order_id for f in book.fills(root)}
    if died := _died_buying(every, symbol, today):
        return [f for f in died if f.order_id not in written]
    rows = [r for r in every if r["event"] == "fill" and r["shares"]]
    own = [r for r in rows if "conf" in r["order_id"] and r["order_id"].endswith(f"-{symbol}")]
    runs = [m.groups() for r in own if (m := RUN_OF.search(r["order_id"]))]
    if runs:  #: only the latest run: an earlier run's big buy was sold by its stop, unseen here
        own = [r for r in own if (m := RUN_OF.search(r["order_id"])) and m.groups() == runs[-1]]
    sold = sum(int(r["shares"]) for r in own if SALE_ID.search(r["order_id"]))
    kept = list[Fill]()
    for i, r in enumerate(r for r in own if not SALE_ID.search(r["order_id"])):
        shares = int(r["shares"])
        gone = min(sold, shares)  #: an earlier buy is cancelled by the sale told from it
        sold -= gone
        if shares > gone:
            kept.append(
                Fill(
                    f"kept-{r['order_id']}-{i}",
                    r["order_id"],
                    symbol,
                    shares - gone,
                    Decimal(0),
                    today,
                )
            )
    return [f for f in kept if f.order_id not in written]


def unbooked(root: Path, account: paper.Account) -> dict[str, Decimal]:
    """Each known line's shares at the broker beyond the desk's book and the order tests' (below
    none: fewer), where they differ."""
    held, gaps = Counter[str](book.summed(root)), dict[str, Decimal]()
    held.update(book.summed(root.parent / DESK))
    for x in known():
        shares = sum((h.shares for h in account.holdings if h.name == paper.own(x)), Decimal(0))
        if gap := shares - held[x.symbol]:
            gaps[x.symbol] = gap
    return gaps


STOOD = ("kept-", "orphan-")  #: how the id of a stand-in fill begins


def _made_real(root: Path, told: Sequence[Fill]) -> None:
    """A stand-in gives way to the fills of its own order once the broker tells them, share for
    share: else the next collect enters the same buy beside it."""
    stood = [f for f in book.fills(root) if f.execution_id.startswith(STOOD)]
    gone = set[str]()
    for name in {f.order_id for f in stood}:
        theirs = [f for f in stood if f.order_id == name]
        real = [f for f in told if f.order_id == name]
        if sum(f.quantity for f in real) == sum(f.quantity for f in theirs):
            gone |= {f.execution_id for f in theirs}
    orders = {f.order_id for f in stood if f.execution_id in gone}
    if gone:
        swap(root, gone, [f for f in told if f.order_id in orders])


def _covers(root: Path, account: paper.Account, door: paper.Door) -> list[paper.Resting]:
    """The door's own client's sell stops, each on a buy the run's book lacks: a stop whose buy is
    booked is no word of any other share."""
    written = {f.order_id for f in book.fills(root)}
    return [
        o
        for o in account.orders
        if o.client == str(door.client) and (o.action, o.kind) == ("SELL", "STP")
        if o.state not in OVER and o.level is not None
        if o.ref.removesuffix("-stop") not in written
    ]


def booked(
    root: Path, account: paper.Account, door: paper.Door, today: date, told: Sequence[Fill] = ()
) -> tuple[str, ...]:
    """BEFORE THE RUN SETTLES, AND BEFORE THE DESK'S CHECK AND RECORD: what the broker holds of a
    known line that is in no book (unbooked) is booked to the order tests' own (RB-571). The tests'
    own fills still told (told), bought or sold, are taken where they come to exactly those shares,
    on a line the desk holds as well. Else, on a line no book holds, shares under a sell stop of
    the door's own client are one stand-in fill of that stop's buy, at its level (the buy's price is
    no longer known), or the run's own kept trail. Anything else, or a short, is left: the desk's
    check names it."""
    _made_real(root, told)
    mine, desk = book.positions(root), book.positions(root.parent / DESK)
    seen = {f.execution_id for f in book.fills(root)}
    stops = _covers(root, account, door)
    said = list[str]()
    for symbol, gap in unbooked(root, account).items():
        covers = [o for o in stops if o.symbol == symbol]
        real = [
            f
            for f in told
            if f.symbol == symbol and "conf" in f.order_id and f.execution_id not in seen
        ]
        whole = sum(f.quantity for f in real) == gap  #: else they are no word of these shares
        alone = symbol not in {*mine, *desk}
        if whole and not (alone and gap > 0):
            book._record(root, real)
            said += [
                f"{symbol} settled from the broker's fills: {f.order_id} {f.quantity:+}"
                for f in real
            ]
            continue
        if not alone or gap <= 0:
            continue
        if sum(o.left for o in covers) < gap and not whole:
            kept = _kept_fills(root, symbol, today)
            if sum(f.quantity for f in kept) != gap:
                continue  #: no stop and no run's own fills: not ours, left and named by the check
            book._record(root, kept)
            said.append(f"{symbol}: {gap} held, booked from this run's own kept fills")
            continue
        name = covers[0].ref.removesuffix("-stop") if covers else ""  #: the buy: booked once
        level = covers[0].level or Decimal(0) if covers else Decimal(0)
        stand = Fill(f"orphan-{today:%Y%m%d}-{symbol}", name, symbol, int(gap), level, today)
        book._record(root, real if whole else [stand])
        said.append(f"{symbol}: {gap} held under this run's own stop, booked from the broker")
    return tuple(said)


def cancel_leftovers(door: paper.Door, account: paper.Account, held: Collection[str]) -> list[str]:
    """Each order of the door's own client still working on a line not `held` is cancelled and
    said; nothing is sold. One the broker will not end is raised, named."""
    mine = [o for o in account.orders if o.client == str(door.client) and o.ref.strip()]
    resting = [o for o in mine if o.state not in OVER and o.symbol not in held]
    if resting:
        said = paper.dial(lambda wire, send: cancel(wire, send, [o.number for o in resting], door))
        stuck = [
            f"{o.ref} ({said.get(o.number, 'no word')})"
            for o in resting
            if said.get(o.number) not in OVER
        ]
        if stuck:
            raise Unsettled(f"an earlier order is still working at the broker: {'; '.join(stuck)}")
        return [
            f"{o.ref}: {o.action} {o.shares} {o.kind} {o.state}, {said[o.number]}" for o in resting
        ]
    return []


def _here(root: Path, venue: str) -> dict[str, int]:
    """What the run's book holds, less the other market's lines: those its own test sells."""
    away = {x.symbol for x in known() if x.venue != venue}
    return {s: n for s, n in book.positions(root).items() if s not in away}


def settle(
    root: Path, broker: Broker, door: paper.Door, account: paper.Account, now: datetime, venue: str
) -> list[str]:
    """R-RUNNER-569: BEFORE A RUN SENDS, what its own earlier runs left at the broker is settled.
    A line of its venue its book holds is SOLD (the sale cancels the line's stop first and puts it
    back if it fails: shares are never left bare, nor left to bar every run); each other order of
    the door's own client still working in the account read is cancelled, and any fill booked to
    this run's book; what was done is said, one line each. A desk order (another client) is never
    touched. A sale the desk's gate refuses is said (the line stays held and stopped, and sits the
    run out, named, as one whose sale went unfilled does); an order the broker will not end is
    raised, named: the run then sends nothing."""
    done, held = list[str](), book.positions(root)
    for line in (x for x in known() if x.symbol in held and x.venue == venue):
        name = _named(line, now.date(), f"conf8{venue.lower()}{now:%H%M}")
        order = Sale(order_id_of(name), line, held[line.symbol], session=name.day)
        try:
            done += _sold(root, broker, door, order, now)
        except (
            Stopped,
            Refused,
        ) as refused:  #: said, never hidden: the line stays held and stopped
            done.append(f"{order.order_id}: not sold, {refused}")
    done += cancel_leftovers(door, account, set(held))
    book.collect(root, broker)
    return done


RETRY_UNDER = Decimal("0.99")  #: a leftover's one limit retry sits this far under its last price


def _sold(root: Path, broker: Broker, door: paper.Door, order: Sale, now: datetime) -> list[str]:
    """A leftover's sale, said; one the broker fills nothing of is tried ONCE more (root-blocker
    row 364; VUSA, 21 Dec 08:45 and 08:53): the shares the book still holds, never more, as a
    limit under the line's last price, on the broker's step where its listing gives one."""
    sold = book.send(root, broker, order, ROOM)
    said, line = [_said(order, sold)], order.line
    left = book.positions(root).get(line.symbol, 0)
    if sold.filled or left <= 0:
        return said
    try:
        retry = _retry(root, door, order, left, now, f"conf8{line.venue.lower()}lmt{now:%H%M}")
    except Unpriced as e:
        return [*said, f"{line.symbol}: no limit sale tried, {e}"]
    return [*said, _said(retry, book.send(root, broker, retry, ROOM))]


def _retry(
    root: Path, door: paper.Door | None, order: Sale, left: int, now: datetime, name: str
) -> Sale:
    """An unfilled sale's one limit retry: the shares still held, never more than it asked."""
    line = order.line
    at = _live(line, now.date(), root.parent) * RETRY_UNDER
    #: no door, no broker to ask (the pretend's run): the price goes as it is
    listed = listing.kept(root.parent, now, [line], door).get(line.symbol) if door else None
    if isinstance(listed, listing.Listing):
        at = listed.floor(at) / listed.magnifier
    ref = order_id_of(_named(line, now.date(), name))
    return replace(order, order_id=ref, quantity=min(left, order.quantity), limit=at)


def _said(order: Sale, sold: book.Sent) -> str:
    """What one sale did, in the run's line."""
    said = f"{order.order_id}: sold {sold.filled} of {order.quantity} {order.line.symbol}"
    return f"{said}: {sold.reason}" if sold.reason else said


def _named(line: Line, today: date, name: str) -> Decision:
    """An order's name: dated its venue's session before today (placing.Paper._cleared)."""
    before = venues.sessions(line.venue, today - 9 * DAY, today)[-2]
    return Decision(name, line.symbol, before, Action.BUY)


class Barless(ValueError):
    """A line with no bar of the session before: the plan leaves it out."""


def _last(line: Line, today: date, home: Path) -> Bar:
    """A line's bar of the session before today, from the desk's store (the long database, IBKR
    first), never the archive; none, and nothing is sized."""
    last = _named(line, today, "bar").day
    try:
        held = keeper.saved(home, today, [line])[0][line]
    except keeper.Stale as e:
        raise Barless(f"{line.symbol}: the store has no bar of {last}: {e}") from e
    bars = [bar for bar in held if bar.day == last]
    if not bars:
        raise Barless(f"{line.symbol}: the store has no bar of {last}, the session before")
    return bars[-1]


class Unpriced(Refused):
    """A line with no price of today: left out; every line so, the run does nothing (O380)."""


class Old(Unpriced):
    """A line whose newest price the gate would call stale."""

    def __init__(self, line: Line, words: str) -> None:
        super().__init__(words)
        self.line = line


def _live(line: Line, today: date, home: Path) -> Decimal:
    """The latest price the store holds of today's session (its last five-minute bar), the live
    price orders.size takes as its market; none held, the line is refused: a stop sized from an
    older close alone may sit over the market (MSTR, 3 Dec: sold at once, the switch pulled)."""
    found = venues.hours(line.venue, today)
    try:
        today_bars = hot_bars.five(home / keeper.HOT, line, found.open, found.close)
    except LookupError:  # the line was never kept: refused below; a missing store file is raised
        today_bars = ()
    if not today_bars:
        raise Unpriced(f"{line.symbol}: the store holds no price of today, {today}, to size it at")
    return today_bars[-1].close


Found = tuple[Bar, Decimal, Aged | None]  #: a line's last bar, its live price, that one's age


def _drawable(line: Line, today: date, fx: Decimal, home: Path, fresh: Fresh | None) -> Found:
    """A line's bar of the session before and its live price, once the desk's own sizer has
    sized a buy of it: a line with no price of today, or trading at or under the stop sized from
    its last close (or whose share outgrows its room), is refused here, never drawn. One whose
    price is old stands unsized while it may be waited on, and is refused once it may not."""
    bar = _last(line, today, home)
    live, aged = (_live(line, today, home), None) if fresh is None else fresh.read(line)
    if fresh and (words := _old(line, aged)):
        if fresh.left > 0:
            return bar, live, aged
        raise Old(line, words)
    size(_named(line, today, "conf"), line, bar.close, fx, ROOM, {}, live)
    return bar, live, aged


def _found(
    lines: Sequence[Line],
    today: date,
    fx: Mapping[str, Decimal],
    home: Path,
    fresh: Fresh | None,
) -> dict[Line, Found]:
    """Each line the plan can use, with its bar of the session before and its live price; a line
    left out is the plan made of the rest, and none left raises the first fault, or, where an old
    price is among them, every line's: an old price is always named."""
    found, gaps = dict[Line, Found](), list[Barless | Refused]()
    for each in lines:  #: a line left out is the plan made of the rest
        try:
            found[each] = _drawable(each, today, fx[each.currency], home, fresh)
        except (Barless, Refused) as e:
            gaps.append(e)
    if not found:  #: any fault but an outage of today's prices is the run's, whatever the order
        faults = [gap for gap in gaps if not isinstance(gap, Unpriced)]
        none = Unpriced(f"no line has a price of today: {'; '.join(map(str, gaps))}")
        old = any(isinstance(gap, Old) for gap in gaps)
        raise faults[0] if faults and not old else none
    return found


def _draw(rng: random.Random) -> tuple[tuple[int, ...], int]:
    """The seed's other draws: the order of the steps and how many times the zoo stop is moved. The
    second buy and its fall stay last (the fall moves the market a day on, past a rate); a sale
    never comes before its buy, so no share is left bare."""
    slots = [0, 1, 1, 2, 2]
    rng.shuffle(slots)
    moves = rng.choice((1, 2))
    slots.insert(slots.index(1) + 1, 1)  #: the first buy's stop is lost and put back (RESTORED)
    if rng.random() < 0.5:  #: half the seeds also send a limit that cannot fill (slot 4)
        slots.insert(rng.randrange(len(slots) + 1), 4)
    return (*slots, 3, 3), moves


def _turn(bars: Mapping[Line, Bar], fx: Mapping[str, Decimal], today: date) -> Line:
    """The session's line, by a written rota of the market's sessions, never by chance: of the
    plain lines the one that traded the most money, the dearest share in pounds, the cheapest,
    a dollar-priced one where pound-priced ones are listed too, and the geared line that traded
    the most (RB-1115). No line of a turn's kind, or before the rota: the busiest."""

    def money(x: Line) -> Decimal:
        return bars[x].close * bars[x].volume * fx[x.currency]

    def price(x: Line) -> Decimal:
        return bars[x].close * fx[x.currency]

    plain = [x for x in bars if x.leverage == 1] or list(bars)
    geared = [x for x in bars if x.leverage > 1]
    busiest = max(plain, key=money)
    dollar = [x for x in plain if x.currency == "USD"]
    other = max(dollar, key=money) if dollar else busiest  #: all dollar: that is the busiest
    turns = [busiest, max(plain, key=price), min(plain, key=price), other]
    turns.append(max(geared, key=money) if geared else busiest)
    held = venues.sessions(busiest.venue, ROTA_FROM, today)
    return turns[max(len(held) - 1, 0) % len(turns)]


def plan(
    lines: Sequence[Line],
    refused: Line,
    today: date,
    fx: Mapping[str, Decimal],
    stamp: str,
    home: Path,
    seed: int | None = None,
    fresh: Fresh | None = None,
) -> Plan:
    """The run's orders: on the line given whose turn the session is (_turn) (or, given a seed,
    the line that seed draws of them, the same line for the same seed and lines),
    sized at its close by the desk's own sizer (a line with no bar of the session before, or one
    with no price of today or one the sizer refuses (trading under its stop) is left out; none left,
    the first refusal that is no outage is raised, or every line's when none has a price of today);
    and one share of the line to be refused. Every order id carries the stamp: book.send answers an
    id the broker already knows from the broker's word of it, so a second run of a day on the
    first's ids would send nothing. Given the run's clock (fresh), each buy tells its price's age,
    and a drawn line whose price is old is raised (Old) while it may still be waited on."""
    if not lines:
        raise ValueError("the broker lists no plain line of the market for the run to trade")
    found = _found(lines, today, fx, home, fresh)
    bars = {line: bar for line, (bar, _, _) in found.items()}
    line = _turn(bars, fx, today)
    rng = random.Random(seed)  # noqa: S311 - a drawn line and order, no secret
    if seed is not None:  #: a soak's round, drawn so the rounds reach every line
        line = rng.choice(sorted(bars, key=lambda line: line.symbol))
    _, live, aged = found[line]
    if words := _old(line, aged):
        raise Old(line, words)
    draw, moves = (
        _draw(rng) if seed is not None else (DEFAULT_DRAW if today < ROTA_FROM else CANCEL_DRAW, 1)
    )
    its = line.venue.lower() + stamp  #: each run names its orders its own: the refusal's too

    def sized(name: str) -> Order:
        decision = _named(line, today, name + its)
        order = size(decision, line, bars[line].close, fx[line.currency], ROOM, {}, live)
        return replace(order, quantity=1, aged=aged)

    first = sized("conf1")  #: ONE SHARE each, never the desk's size (O661)
    named = _named(line, today, f"conf2{its}")
    sale = Sale(order_id_of(named), line, 1, session=named.day)
    refusal = _named(refused, today, "conf0" + its)
    gone = _named(line, today, f"zoo_conf5{its}")
    zoo_sale = Sale(order_id_of(gone), line, 1, session=gone.day)
    zoo = sized("zoo_conf4")
    second = sized("conf3")
    rest = replace(sized("conf6"), limit=_never(live)) if 4 in draw else None
    return Plan(today, refusal, first, sale, second, stamp, zoo, zoo_sale, draw, moves, rest, fx)


def _send(side: Side, order: Order | Sale) -> str:
    """An order through the desk's send path, only on a clean check; and its answer. A buy goes
    on the store's price of that moment, an old one waited on first; still old, the gate refuses."""
    fresh = side.fresh if isinstance(order, Order) else None
    if fresh:
        fresh.waited(order.line)
    found = side.check()
    while fresh and not found and fresh.waited(order.line):  #: the check took its own seconds
        found = side.check()
    if found:
        raise Refused(f"{order.order_id}: not sent, the day's check named: {'; '.join(found)}")
    if fresh and isinstance(order, Order):
        order = fresh.priced(order)
    sent = book.send(side.root, side.broker, order, ROOM)
    done = f"{order.order_id}: {sent.filled} of {order.quantity} shares done"
    return done + f" ({sent.reason})" * bool(sent.reason)


def _gate(side: Side, run: Plan) -> str:
    """THE REFUSAL: a buy of a line no retail customer may buy goes to the desk's own gate
    (day._buy), which must refuse it, in its own words, before anything leaves; else an error."""
    line = next(x for x in known() if x.symbol == run.refusal.symbol)
    sent = day._buy(side.root, side.broker, run.refusal, line, NOT_SIZED, ROOM, run.today, None)
    if sent.blocker is not Blocker.GATE or sent.filled:
        raise ValueError(f"{sent.order_id}: the gate did not refuse it: {sent.reason}")
    return sent.reason or ""


def _restop(side: Side, run: Plan) -> str:
    """THE ZOO BUY'S STOP MOVED, on whichever side rests it (the zoo's, or the desk's as at IDTL),
    down a hundredth: the same side still rests a stop after the move, else an error; then sold."""
    symbol, broker = run.zoo.line.symbol, cast(Restopping, side.broker)

    def resting() -> list[int]:  # the sides (0 the desk's, 1 the zoo's) that rest a stop on it
        return [n for n, stops in enumerate(broker.sides()) if symbol in dict(stops)]

    if not (before := resting()):
        raise ValueError(f"{run.zoo.order_id}: no stop rests on {symbol} to be moved")
    for n in range(run.moves):
        level = (run.zoo.stop * Decimal("0.99") ** (n + 1)).quantize(Decimal("0.01"))
        broker.restop(symbol, level, bool(before[0]))
        if resting() != before:
            raise ValueError(f"{run.zoo.order_id}: the stop on {symbol} was lost in its move")
    return f"stop moved to {level}; {_send(side, run.zoo_sale)}"


def _restored(side: Side, run: Plan) -> str:
    """THE STOP GONE MISSING: the first buy's stop is cancelled behind the desk's back, the desk's
    own recovery rests it again at the level its book kept, and the same side rests it; else an
    error."""
    symbol, broker = run.first.line.symbol, cast(Restopping, side.broker)
    lost = f"{run.first.order_id}-stop"
    if (level := book.levels(side.root).get(lost)) is None:
        raise ValueError(f"{run.first.order_id}: the book kept no level for its stop")

    def rests() -> bool:
        return symbol in dict(broker.sides()[0])

    if not rests():
        raise ValueError(f"{run.first.order_id}: no stop rests on {symbol} to be lost")
    broker.cancel_stop(symbol)
    if rests():
        raise ValueError(f"{run.first.order_id}: the stop on {symbol} rests after its cancel")
    if isinstance(broker, Pretend):  #: its stop keeps no name to be put back under
        broker.put_stop_back(symbol, level)
    else:
        cast(Recovering, broker).put_stop_back(symbol, level, ref=lost)
    if not rests():
        raise ValueError(f"{run.first.order_id}: the stop on {symbol} was not put back")
    return f"stop cancelled, put back at {level}"


def _limit(side: Side, run: Plan) -> str:
    """THE LIMIT THAT CANNOT FILL: sent, it rests; cancelled, it is gone; else an error."""
    o = cast(Order, run.rest)
    sent = _send(side, o)
    try:
        got = tuple(side.broker.cancel())
    except Disconnected as lost:  #: the limit may rest: cancel it once the broker answers
        again = tuple(side.broker.cancel())  #: none named: it was gone before the link broke
        if again not in ((o.order_id,), ()):
            raise ValueError(
                f"{o.order_id}: after the link was lost its cancel named {again}"
            ) from lost
        raise Disconnected(
            f"{lost}; {o.order_id} {'cancelled' if again else 'no longer working'}"
        ) from lost
    gone = "withdrawn by the desk" in sent or "Cancelled, 0 shares" in sent
    if got != (o.order_id,) and (got or not gone):
        raise ValueError(f"{o.order_id}: its cancel named {got}, the limit alone was due: {sent}")
    if o.order_id in side.broker.cancel():
        raise ValueError(f"{o.order_id}: the limit is still working after its cancel")
    return f"{sent}; cancelled and seen gone"


def _silence(fault: BaseException) -> bool:
    """The broker did not answer in time: a TimeoutError, or the Alarm (book.send) it caused."""
    return isinstance(fault, TimeoutError) or isinstance(fault.__cause__, TimeoutError)


def _leave(side: Side, run: Plan) -> str:
    """THE ACCOUNT PUT BACK: working orders cancelled, shares sold, the check clean; or an error."""
    cancelled = tuple(side.broker.cancel())
    if run.rest is not None and run.rest.order_id in cancelled:
        raise ValueError(f"{run.rest.order_id}: the limit was left resting at the end of the run")
    did = [f"cancelled {name}" for name in cancelled]
    book.collect(side.root, side.broker)
    lines, kept = {x.symbol: x for x in known()}, book.positions(side.root)
    strange = [f"{s} {kept[s]} held, a line the desk does not know" for s in kept if s not in lines]
    for symbol, shares in kept.items():
        line = lines.get(symbol)
        if line is None or line.venue != run.second.line.venue or symbol in side.out:
            continue  #: unknown, named below; the other market's, or sat out: left, named
        try:
            did += _closed_out(side, run, line, shares)
        except (Crash, TimeoutError, book.Alarm) as silent:
            side.broker.cancel()  #: the sale left working is pulled, a fill of it booked
            book.collect(side.root, side.broker)
            if not _silence(silent):
                raise
            bare = ", ".join(f"{s} {n}" for s, n in _here(side.root, line.venue).items())
            raise TimeoutError(f"{silent}; shares {BARE}: {bare}") from silent  #: no stop is left
    if strange:
        raise ValueError(f"the account is not as found: {'; '.join(strange)}")
    unsold = tuple(side.broker.cancel())  #: a halted line leaves its sale working: pulled
    mine = {s for s, x in lines.items() if x.venue == run.second.line.venue and s not in side.out}
    did += _unstop(side, mine)
    found, venue = side.check(), run.second.line.venue
    held = {s: n for s, n in _here(side.root, venue).items() if s not in side.out}
    resting = {s: n for s, n in side.broker.stops() if s in mine}  #: over a share not held: unsafe
    if found or held or unsold or resting:
        raise ValueError(
            f"the account is not as found: the book holds {held}; the check: {found}; "
            f"left working: {unsold}; stops still resting: {resting}; done: {did}"
        )
    return "; ".join(did) or PUT_BACK


def _closed_out(side: Side, run: Plan, line: Line, shares: int) -> list[str]:
    """One line's closing sale, said; one that fills nothing is pulled and tried ONCE more as a
    limit just under the line's last price (29 Dec 15:12: 2MU accepted, never filled)."""
    venue = run.second.line.venue.lower()
    name = _named(line, run.today, f"conf9{venue}{run.stamp}")
    order = Sale(order_id_of(name), line, shares, session=name.day)
    said = [_send(side, order)]
    if book.positions(side.root).get(line.symbol, 0) < shares:
        return said
    side.broker.cancel()  #: never two sales of the same shares at work
    book.collect(side.root, side.broker)
    if (left := book.positions(side.root).get(line.symbol, 0)) <= 0:
        return said
    now = datetime.combine(run.today, time(12), UTC)  #: only its day is read
    try:
        retry = _retry(side.root, side.door, order, left, now, f"conf9{venue}lmt{run.stamp}")
    except Unpriced as e:
        return [*said, f"{line.symbol}: no limit sale tried, {e}"]
    return [*said, _send(side, retry)]


def _unstop(side: Side, venue: Collection[str]) -> list[str]:
    """A stop over a line no longer held is cancelled, either side's: it could sell nothing held."""
    broker, held = cast(Restopping, side.broker), dict(side.broker.holdings())
    bare = [
        (s, zoo)
        for zoo, stops in zip((False, True), broker.sides(), strict=True)
        for s, _ in stops
        if s in venue and s not in side.out and not held.get(s)
    ]
    for s, zoo in bare:
        broker.cancel_stop(s, zoo)
    return [f"cancelled the {'zoo' if zoo else 'desk'}'s stop over no {s} share" for s, zoo in bare]


def _steps(run: Plan) -> tuple[tuple[str, Callable[[Side], str | None]], ...]:
    """The run's steps, each with its name: what it answers, or nothing beyond having been done."""
    chains = (
        [("a refusal", lambda side: _gate(side, run))],
        [
            (FIRST, lambda side: _send(side, run.first)),
            (RESTORED, lambda side: _restored(side, run)),
            (SALE, lambda side: _send(side, run.sale)),
        ],
        [(ZOO, lambda side: _send(side, run.zoo)), (MOVED, lambda side: _restop(side, run))],
        [
            (BOUGHT, lambda side: _send(side, run.second)),
            (TRIGGER, lambda side: side.fall(run.second)),
        ],
        [(UNFILLED_LIMIT, lambda side: _limit(side, run))],
    )  #: inside a chain the order is fixed: a sale never comes before the buy it sells
    nexts = [iter(chain) for chain in chains]
    drawn = tuple(next(nexts[n]) for n in run.draw)
    return (*drawn, ("the account left as found", lambda side: _leave(side, run)))


def drawn(run: Plan, seed: int | None) -> str:
    """What the seed drew, said: the steps' order and the stop's moves; no seed, nothing drawn."""
    if seed is None:
        return ""
    order = "; ".join(name for name, _ in _steps(run)[:-1])
    return f" Steps in the order: {order}; stop moved {run.moves}x."


def _seen(side: Side, since: int) -> str:
    """What a step left, as the desk sees any broker: new fills, holdings, resting stops."""
    book.collect(side.root, side.broker)
    fills = [f"{f.order_id} {f.quantity:+} at {f.price}" for f in book.fills(side.root)[since:]]
    held = [f"{name} {shares}" for name, shares in side.broker.holdings() if shares]
    stops = [f"{name} {shares}" for name, shares in side.broker.stops()]
    left = {"fills": fills, "held": held, "stops": stops}
    return "; ".join(f"{what}: {', '.join(of) or 'none'}" for what, of in left.items())


def live(
    side: Side, run: Plan, note: Callable[[str, str], None], unfilled: frozenset[str] = frozenset()
) -> list[str]:
    """A RUN AT ONE BROKER: each step noted as it is done; the names of those that failed. A buy
    the broker left unfilled (or, at the pretend, one given as unfilled) is a named no-fill, and
    the step that needs its fill is not tried: no fill is the broker's, never a failure."""
    steps, failed, empty, skipped = _steps(run), list[str](), set(unfilled), list[str]()
    buys = {FIRST: run.first, ZOO: run.zoo, BOUGHT: run.second}
    ids = {**buys, RESTORED: run.first, SALE: run.sale, MOVED: run.zoo_sale, TRIGGER: run.second}
    for name, act in steps:
        since, said = len(book.fills(side.root)), UNTRIED
        try:
            if NEEDS.get(name) in empty:
                said = NO_FILL_UNTRIED
            elif not failed or name == steps[-1][0]:
                said = NO_FILL if name in unfilled else (act(side) or "done")
                if name in buys and not any(
                    f.order_id == buys[name].order_id for f in book.fills(side.root)[since:]
                ):
                    empty.add(name)
                    said = said if name in unfilled else f"{NO_FILL}: {said}"
                said = f"{said}; {_seen(side, since)}"
        except (
            Disconnected
        ) as lost:  #: unknown whether it left: this step only is skipped, the rest go on
            said = f"{SKIPPED}{lost} (order {getattr(ids.get(name), 'order_id', 'none')})"
            skipped.append(name)
            empty.add(name)
        except Exception as fault:  # noqa: BLE001 - a step that fails is the run's finding, named
            said = f"{FAILED}{type(fault).__name__}: {fault}"
            if _silence(fault):  #: the broker's silence names its question
                said += SILENCE_AT.format(name, run.second.line.symbol)
            failed.append(name)
        note(name, said)
    return failed + skipped


def pretend(
    run: Plan,
    price: Decimal | None = None,
    rests: bool = False,
    bought: int = 0,
    sold: int = 0,
    unfilled: frozenset[str] = frozenset(),
) -> dict[str, str]:
    """The run at the pretend broker: the sizing prices, a refusal, and the stop triggered at
    the price given, the real stop's fill (a stop put above the market sells at the market, as
    IBKR's does); without one, a fall to the stop's own level. With rests, the stop is left
    resting unsold, as London's rested on 16 November: the last step then sells the shares.
    Given the shares the real buy and the real stop filled (a part fill, its rest withdrawn:
    IDTL's buy and IB1T's stop, 8 Dec), it fills those, never all the order asked."""
    if bought:
        run = replace(run, second=replace(run.second, quantity=bought))
    today, buy = run.today, run.second
    at = buy.stop if price is None else price
    bars = {buy.line: (Bar(today, *(buy.price,) * 4, 0), Bar(today + DAY, *(at,) * 4, 0))}
    broker = Pretend(bars, {})
    broker.open(today)
    said: dict[str, str] = {}

    def fall(_: Order) -> None:
        if rests:
            return
        if sold:  #: the real stop sold only part: the pretend's rests below the bar, the part sold
            broker.restop(buy.line.symbol, Decimal(0))
        broker.open(today + DAY)
        if broker.holdings():  #: the stop above the market: it sells at once, at that bar
            broker.place(
                Sale(f"{buy.order_id}-stop", buy.line, sold or buy.quantity, session=today)
            )

    with TemporaryDirectory() as scratch:
        live(Side(Path(scratch), broker, lambda: (), fall), run, said.__setitem__, unfilled)
    return said
