"""reports - WHAT THE PAPER BROKER SAYS WAS DONE, AND WHOSE IT IS: the fills made on the
paper account today and the orders ended on it, asked through the one door (desk/paper.py),
and each fill and each resting order told apart as the desk's own or anyone else's. Only
questions are sent.

The desk's own is what the desk's own client placed under an order id of the desk's, which
the broker carries as the order's reference. A fill of the desk's own comes back as the
ledger keeps it (broker.Fill): under the broker's execution id, with the desk's order id, its
line's symbol, and its price turned from the broker's unit (pence on some London lines)
back into the line's currency. A fill or an order of anyone else's is kept apart, exactly
as the broker gave it. An answer the desk cannot read or cannot trust stops the reading."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import BinaryIO

from desk import paper
from desk.book_parts2 import _revision
from desk.broker import Fill
from desk.listing import Listing, Unlisted
from desk.paper import Resting

ASK_FILLS, ASK_ENDED = 7, 99  #: what this module sends: two questions, neither places an order
FILL, FILLS_END = paper.FILL, "55"  #: the answers, by the gateway's own numbers
ENDED, ENDED_END = "101", "102"
NUMBER = "1"  #: the number the desk gives its one question, which the answers carry back
SIDES = {"BOT": 1, "SLD": -1}  #: the broker's words for a fill that bought and one that sold
#: When a fill was made, as the gateway tells it: the day and the time, on a clock it names.
WHEN = re.compile(r"(\d{8} \d\d:\d\d:\d\d) (\S.*)")
#: The clock the gateway tells each venue's fills on, seen on real fills of both: the one
#: it keeps the exchange's hours on (for London an hour ahead of London's own, the same day
#: all session long), so a fill's day there is the day of its session.
CLOCKS = {"LSE": "MET", "US": "US/Eastern"}
#: The broker's words for an order it holds and will act on: a stop in either is resting.
HELD = frozenset({"PreSubmitted", "Submitted"})


@dataclass(frozen=True)
class Execution:
    """One fill as the broker reports it, whoever's order made it."""

    execution_id: str  #: the broker's own lasting id for the fill
    client: str  #: the client id that placed its order
    ref: str  #: the reference its order was placed under: on the desk's own, the desk's order id
    account: str
    contract: str  #: the broker's own number for what was traded
    symbol: str
    shares: Decimal  #: positive bought, negative sold
    price: Decimal  #: in the broker's unit: pence on some London lines
    made: datetime  #: when it was made, on the clock the gateway names
    clock: str  #: that clock, in the gateway's word for it

    def __post_init__(self) -> None:
        """It has an id to be kept under, shares that moved, and a price that is a price."""
        if not (self.execution_id and self.shares.is_finite() and self.shares and self.price > 0):
            raise ValueError(f"a fill the desk cannot trust: {self}")


@dataclass(frozen=True)
class Fills:
    #: The desk's own, as its ledger keeps them, in the order given: a line's in the order made.
    ours: tuple[Fill, ...]
    others: tuple[Execution, ...]  #: every other fill on the account, as the broker gave it
    #: The desk's own fills on a line the broker no longer lists: parked alone, never priced,
    #: each named by its symbol and execution id.
    unlisted: tuple[Execution, ...] = ()


@dataclass(frozen=True)
class Orders:
    """The orders the broker lists as open on the account, by whose they are."""

    #: The desk's own stops resting to sell, entry by entry: its line's symbol and the shares
    #: the broker still holds it for, as the desk's one comparison takes them (book.differences).
    stops: tuple[tuple[str, Decimal], ...]
    #: The desk's own orders that are no such stop: one still to fill, or a stop the broker is
    #: not holding (not yet taken, refused, being cancelled). None of them protects.
    unsettled: tuple[Resting, ...]
    others: tuple[Resting, ...]  #: every order of anyone else's


def _execution(fields: list[str]) -> Execution:
    if len(fields) != 31:
        raise ValueError(f"a fill of a shape the desk does not read: {fields}")
    contract, symbol, execution_id, time, account, side, shares, price, client, ref = (
        fields[n] for n in (3, 4, 14, 15, 16, 18, 19, 20, 22, 26)
    )
    when, count = WHEN.fullmatch(time), paper.number(shares, fields)
    if when is None or side not in SIDES or count.is_signed():
        raise ValueError(f"a fill the desk cannot trust: {fields}")
    return Execution(
        execution_id,
        client,
        ref,
        paper.only(account),
        contract,
        symbol,
        SIDES[side] * count,
        paper.number(price, fields),
        datetime.strptime(when[1], "%Y%m%d %H:%M:%S"),  # noqa: DTZ007 its clock is kept beside it
        when[2],
    )


def converse(wire: BinaryIO, send: paper.Send, door: paper.Door) -> tuple[Execution, ...]:
    """Ask over an open connection for every fill made on the account today, whoever's order
    made it, reading until the gateway says the list is whole. The broker's note of each
    fill's fee is passed over (paper.other)."""
    paper.start(wire, send, door)
    send(paper.message(ASK_FILLS, 3, NUMBER, 0, "", "", "", "", "", ""))
    found: list[Execution] = []
    while True:
        fields = paper.receive(wire)
        if fields[:2] == [FILL, NUMBER]:
            found.append(_execution(fields))
        elif fields[0] == FILLS_END and fields[2:] == [NUMBER]:
            return tuple(found)
        else:
            paper.other(fields)


def read(door: paper.Door, seconds: float | None = None) -> tuple[Execution, ...]:
    """Every fill the paper broker made on the account today, as the gateway gives them now, less
    those the door sets apart."""
    made = paper.dial(lambda wire, send: converse(wire, send, door), **paper.waiting(seconds))
    gone = door.apart.fills if door.apart else frozenset()
    return tuple(e for e in made if _revision(e.execution_id)[0] not in gone)


@dataclass(frozen=True)
class Ended:
    """An order the broker will not work again, as it lists it among the day's ended ones.
    That list names no client (38 real ones seen), so whose an order is rests on its
    reference alone. The shares it gives as the order's were none on each one filled and all
    of them on each one cancelled, so they are read as the shares never done; one part
    filled and then cancelled has not been seen."""

    ref: str  #: the reference it was placed under: on the desk's own, the desk's order id
    state: str  #: the broker's word for how it ended: "Filled", "Cancelled"
    filled: Decimal
    left: Decimal  #: the shares never done: none on one filled whole


def finished(wire: BinaryIO, send: paper.Send, door: paper.Door) -> tuple[Ended, ...]:
    """Ask over an open connection for every order ended on the account today, whoever
    placed it, reading until the gateway says the list is whole."""
    paper.start(wire, send, door)
    send(paper.message(ASK_ENDED, 0))
    found: list[Ended] = []
    while True:
        fields = paper.receive(wire)
        if fields == [ENDED_END]:
            return tuple(found)
        if fields[0] != ENDED:
            paper.other(fields)
        elif len(fields) != 101 or not fields[77].isalpha():  #: its state, a word, in its place
            raise ValueError(f"an ended order of a shape the desk does not read: {fields}")
        else:
            left, account, ref, state, filled = (fields[n] for n in (13, 19, 22, 77, 87))
            paper.only(account)
            done = paper.number(filled, fields), paper.number(left, fields)
            found.append(Ended(ref, state, *done))


def ended(door: paper.Door, seconds: float | None = None) -> tuple[Ended, ...]:
    """Every order ended on the account today, whoever placed it, as the gateway lists them
    now: the filled and the cancelled."""
    return paper.dial(lambda wire, send: finished(wire, send, door), **paper.waiting(seconds))


def stop_to_sell(order: Resting) -> bool:
    """Whether an order is a plain stop to sell: the one kind that protects a holding."""
    return (order.action, order.kind) == ("SELL", "STP")


def ours(door: paper.Door, client: str, ref: str, symbol: str = "", zoo: bool = False) -> bool:
    """Whether an order, or a fill of one, is the door's own: placed by its own client,
    under an order id of the desk's, and not on a line the account held when the door's
    process put its share apart (the real desk's, which the door's client only shares a
    number with). With zoo, the zoo's client is the desk's own too, to the desk's door and
    the zoo's (the readers of the whole account); the side operations ask for their own
    client alone. Anything else is someone else's: a hand at the broker's screen, the old
    desk, another program."""
    if door.apart and symbol in {name.split()[0] for name in door.apart.holdings}:
        return False
    own = paper.SIDE if zoo and str(door.client) in paper.SIDE else {str(door.client)}
    return client in own and bool(ref.strip())


def _line(contract: str, listings: Mapping[str, Listing | Unlisted]) -> Listing | None:
    """The desk's line the broker gives a number for, or none: the desk orders listed lines
    alone, so a fill of its own on anything else it cannot explain, nor price."""
    for listed in listings.values():
        if isinstance(listed, Listing) and listed.contract == contract:
            return listed
    return None


def adrift(
    resting: Iterable[Resting], listings: Mapping[str, Listing | Unlisted], door: paper.Door
) -> tuple[Resting, ...]:
    """The desk's own orders (either side's) on no line the broker lists for it now: a line it
    has stopped listing, or lists under a new number, or one no longer the desk's."""
    known = {x.contract for x in listings.values() if isinstance(x, Listing)}
    return tuple(
        o
        for o in resting
        if o.contract not in known and ours(door, o.client, o.ref, o.symbol, zoo=True)
    )


def fills(
    executions: Iterable[Execution],
    listings: Mapping[str, Listing | Unlisted],
    door: paper.Door,
    zoo: bool = False,
) -> Fills:
    """The broker's fills told apart: the desk's own as its ledger keeps them, each priced
    in its line's currency, and everyone else's as given. listings is each line as the
    broker lists it now (listing.read). A fill of the desk's own that cannot be given whole
    and once is an error raised, never left out: not in whole shares, its
    day not told on its exchange's clock, made before the line's last, or given twice; one on no
    listed line is parked alone in unlisted, the other lines' still read. A fill the
    broker corrects is read once, at its latest version (book_parts2._revision)."""
    own: list[Fill] = []
    others: list[Execution] = []
    unlisted: list[Execution] = []
    last: dict[str, datetime] = {}
    for e in executions:
        if not ours(door, e.client, e.ref, e.symbol, zoo):
            others.append(e)
            continue
        listed = _line(e.contract, listings)
        if listed is None:
            unlisted.append(e)
            continue
        symbol, price = listed.line.symbol, e.price / listed.magnifier
        faults = {
            "not in whole shares": e.shares != int(e.shares),
            "not told on its exchange's clock": e.clock != CLOCKS[listed.line.venue],
            "made before the line's last": last.get(symbol, e.made) > e.made,
        }
        if any(faults.values()):
            wrong = ", ".join(fault for fault, found in faults.items() if found)
            raise ValueError(f"a fill of the desk's own {wrong}: {e}")
        last[symbol] = e.made
        own.append(Fill(e.execution_id, e.ref, symbol, int(e.shares), price, e.made.date()))
    versions = Counter(fill.execution_id for fill in own)
    twice = sorted(fill for fill, times in versions.items() if times > 1)
    if twice:
        raise ValueError(f"fills of the desk's own given twice: {twice}")
    latest: dict[str, Fill] = {}
    for fill in own:
        name = _revision(fill.execution_id)[0]
        held = latest.get(name, fill)
        latest[name] = max(held, fill, key=lambda f: _revision(f.execution_id)[1])
    return Fills(tuple(latest.values()), tuple(others), tuple(unlisted))


def orders(
    resting: Iterable[Resting],
    listings: Mapping[str, Listing | Unlisted],
    door: paper.Door,
    zoo: bool = False,
) -> Orders:
    """The orders the broker lists as open told apart: the desk's own stops resting to
    sell, the desk's own other orders, and everyone else's. resting is the account's open
    orders (paper.read); listings, each line as the broker lists it now (listing.read); door,
    who is asking. One of the desk's own on no listed line (adrift) is unsettled: nothing is
    known to be protected by it, and the day's check names it (desk/clearance.py)."""
    names = {x.contract: x.line.symbol for x in listings.values() if isinstance(x, Listing)}
    stops: list[tuple[str, Decimal]] = []
    unsettled: list[Resting] = []
    others: list[Resting] = []
    for order in resting:
        if not ours(door, order.client, order.ref, order.symbol, zoo):
            others.append(order)
            continue
        name = names.get(order.contract)
        if name is not None and stop_to_sell(order) and order.state in HELD:
            stops.append((name, order.left))
        else:
            unsettled.append(order)
    return Orders(tuple(stops), tuple(unsettled), tuple(others))
