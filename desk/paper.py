"""paper - THE ONE DOOR TO THE PAPER BROKER: IB Gateway's paper port on this machine, spoken
to with the standard library alone. Here the desk reads the account's holdings and the
orders resting on it, and sets them against its own book. Every conversation with the
gateway goes through this door (`dial`); what is sent that is no question, an order and a
cancel of one of the desk's own, is sent by desk/placing.py alone.

The gateway speaks in messages: four bytes of length, then fields each ended by a zero byte,
the first naming the message's kind. The desk offers one version of that language and
refuses any other, so each message it reads has one known shape."""

from __future__ import annotations

import contextlib
import re
import socket
import struct
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Context, Decimal
from enum import Enum
from typing import BinaryIO, Generic, TypeVar, cast

from desk import book
from desk.bars import Five
from desk.broker import Disconnected
from desk.lines import Line

HOST, PORT = "127.0.0.1", 4002  #: the paper port on this machine: the only door the desk dials
DESK = 222  #: the desk's own client id at the gateway (docs/DECISIONS.md)
ZOO_CLIENT = 224  #: the zoo's own client id: its stops rest under it
SIDE = frozenset({str(DESK), str(ZOO_CLIENT)})  #: the desk's side of the account: its and the zoo's
VERSION = "176"  #: the one version of the gateway's language the desk reads
#: How long the knock and every conversation wait at each step; a gateway silent for longer has
#: not answered. Measured 15 Nov 2026 (docs/DECISIONS.md, R-RUNNER-180): the knock 0.01 s and a
#: whole account read 0.1 s warm, 0.14 and 0.18 s with 24 busy processes: 30 s is a hundredfold,
#: and still well inside one five-minute step for a dead gateway.
SECONDS = 30
#: How long a bars question waits at each step: IBKR's history farm answers a question in 30.2 to
#: 30.3 s whatever its span (a VUAG one of 10 minutes, 30 minutes, two hours; an hour 21.5 s,
#: measured 11 Dec 08:27-08:31, eufarm and euhmds OK), so SECONDS, measured for an account read,
#: failed every LSE five-minute round from 08:04. Only a bars question waits so (pattern 24).
HISTORY_SECONDS = 120
#: How long an order at the market is given to fill, in silence, once sent (desk/placing.py): it is
#: cancelled and told as withdrawn only after this. Three market buys in London were cancelled at
#: 30 s with nothing filled (16 Nov 08:06, 19 Nov 08:10 VHYG, 19 Nov 08:35 VUSA; the tape
#: conformance/trades-london-20261119-0835.csv: 31 s sent to cancelled, none filled before or after
#: the cancel, the same buy filled within a second at 09:36). The gateway keeps no API log of
#: IBKR's own status times, so the fill time is not measured; 120 s is two minutes within one
#: five-minute step, the cancel and the reads after it still inside it. Tune it from the tapes.
#: 23 Nov 08:37: VHYG again unfilled in 120 s (broker Cancelled, 0 filled; tape
#: trades-london-20261123-0835.csv), filled in a second at 09:06: the real side's wait and
#: withdrawal are true; the pretend broker, filling at once, is the side that differs.
FILL_SECONDS = 120
#: The most, in all, the desk waits for the gateway to close its side after a good conversation:
#: one deadline however the gateway trickles. A gateway that ignores the half-close costs this per
#: conversation, so MAX_ORDERS counts it beside the fill wait (pattern 24).
CLOSE_SECONDS = 2
CLOSE_BYTES = 4096
#: The desk step's time (the runner kills it after this) and the margin kept beside the fills.
STEP_SECONDS, STEP_MARGIN = 900, 60
#: What a step may wait beside its orders, each SECONDS, when the broker is silent: the knock, a
#: recovery's two lines (running_parts._one) and the stop pass's first stop (restop._moved).
OTHER_SECONDS = 4 * SECONDS
#: The most market orders one round sends, each waiting FILL_SECONDS and CLOSE_SECONDS in the step.
MAX_ORDERS = (STEP_SECONDS - STEP_MARGIN - OTHER_SECONDS) // (FILL_SECONDS + CLOSE_SECONDS)
#: The kinds of message, by the gateway's own numbers.
ACCOUNTS, READY, NEWS, STATUS = "15", "9", "4", "3"
HOLDING, HOLDINGS_END, ORDER, ORDERS_END = "61", "62", "5", "53"
FILL, FEE = "11", "59"  #: a fill, and the broker's note of its fee (read in desk/reports.py)
#: What the desk sends: none places an order.
START, ASK_HOLDINGS, ASK_ORDERS, ASK_BARS = 71, 61, 16, 20
ASK_TRADES, STOP_TRADES = 1, 2  #: the question of a line's every trade, and its end
READ_ONLY = frozenset(
    {START, ASK_HOLDINGS, ASK_ORDERS, ASK_BARS, ASK_TRADES, STOP_TRADES}
)  #: the fixed list of questions
TICKS = frozenset(
    {"1", "2", "45", "58", "81"}
)  #: price, size, generic, data-type and parameter ticks of a market-data question: passed over
TICK_STRING, RT_VOLUME = "46", "48"  #: a string tick, and its kind that gives each trade
UNSET_PRICE = "0E-16"  #: the price the gateway writes in an RTVolume entry that has none
RT_TRADES = "233"  #: the generic tick that streams every trade with its millisecond moment
BARS = "17"  #: the answer to a question of bars: one message, the bars all in it
UNASKED = "-1"  #: the number a fill carries when no question of the desk's asked for it


class SecondLogin(ConnectionError):
    """Another login has taken the broker session: the link itself has not dropped."""


#: the words of the refusal (code 162) a price question meets while another login holds the session
OTHER_ADDRESS = "connected from a different IP address"
#: the second-login refusal the last price question met, none once one is answered. It is the
#: whole process's: the session is the account's, whichever door asked.
_PRICES_REFUSED: list[str] = []


def prices_refused() -> str | None:
    """The broker's words if it is refusing prices because another login holds the session."""
    return _PRICES_REFUSED[0] if _PRICES_REFUSED else None


def _asked_price(talk: Slow[T]) -> T:
    """Ask a price question, keeping whether it was refused for a second login. Any other
    failure says nothing of the login, and leaves what was known."""
    try:
        answer = dial(talk)
    except SecondLogin as refused:
        _PRICES_REFUSED[:] = [str(refused)]
        raise
    _PRICES_REFUSED.clear()
    return answer


class Kind(Enum):
    """What a gateway code means to the door, and so what the door does with it."""

    FEED = "a price feed's news: passed over"
    LINK_DOWN = "the link is down: an order sent just before is unknown (Disconnected)"
    LINK_BACK = "the link is back, or one lookup broke: Disconnected only if an order was sent"
    CANCELLED = "an order was cancelled: news of an order, and no fault"
    NO_LISTING = "the gateway lists nothing under a name: the listing's own answer"
    NO_DATA = "the gateway has no data for the question: a refusal, named"
    SECOND_LOGIN = "another login has taken the broker session: close the other login"
    REFUSED = "the gateway refused an order or its cancel: a refusal, named"


#: IBKR's answers, each code with its one kind: the only home of what a code means. A code not
#: here is a fault named in IBKR's words (2157, that it cannot look lines up, is LINK_BACK: no
#: order's news, but what it did with an order sent just before is unknown).
ANSWERS = {
    **dict.fromkeys(map(str, range(2100, 2170)), Kind.FEED),  # IBKR's published warning run
    **dict.fromkeys(("1100", "2110"), Kind.LINK_DOWN),
    **dict.fromkeys(("1101", "1102", "2157"), Kind.LINK_BACK),
    "202": Kind.CANCELLED,
    "200": Kind.NO_LISTING,
    "162": Kind.NO_DATA,
    "10197": Kind.SECOND_LOGIN,
    **dict.fromkeys(("201", "10147"), Kind.REFUSED),
}
FEED_UNTOLD = frozenset(("2103", "2104", "2105", "2106", "2107", "2108", "2119", "2158"))
CANCELLED = "202"  #: its notice that an order was cancelled
#: The codes that are news of the link (read by the fault plays of SimCity, never a second list).
LINK = frozenset(c for c, k in ANSWERS.items() if k in (Kind.LINK_DOWN, Kind.LINK_BACK))
Send = Callable[[bytes], object]  #: what puts the desk's bytes on the connection
#: A stop's level is read to twelve digits, finer than any price step: the gateway's own arithmetic
#: leaves a stray tail beyond them (29 Dec, ISF: 957.9000000000001 for a stop placed at 957.9).
LEVEL_DIGITS = Context(prec=12)
PLAIN = re.compile("-?[0-9]+([.][0-9]+)?")  #: a number as the gateway writes one
T = TypeVar("T")


class NotPaper(Exception):
    """The gateway answered for an account that is not a paper one: the desk stops there."""


def only(code: str) -> str:
    """An account's code, given back if it is a paper one's: the broker starts a paper
    account's code with a D, and no other's."""
    if not code.startswith("D"):
        raise NotPaper(f"account {code!r} is not a paper account: this desk is paper only")
    return code


class Shadowed(Exception):
    """A shadow desk's door was asked to reach the paper account: it lives the day as if
    trading, and never reads, places or cancels at the account (his words, 22 Dec)."""


def number(text: str, fields: list[str]) -> Decimal:
    """A number from a message of the gateway's: plain digits, with a point perhaps. Nothing,
    not-a-number, an infinity and the broker's own "unset" (written with an exponent) are
    refused, and the message named."""
    if PLAIN.fullmatch(text) is None:
        raise ValueError(f"{text!r} is no plain number, in the gateway's message: {fields}")
    return Decimal(text)


@dataclass(frozen=True)
class Holding:
    account: str
    symbol: str
    kind: str  #: the broker's word for what is held: "STK" is a share or a fund
    currency: str
    shares: Decimal

    def __post_init__(self) -> None:
        """Its kind and its currency are one word each, so the name it is compared under
        (symbol, kind, currency) reads one way only; and its shares are a number."""
        if not (self.kind.isalnum() and self.currency.isalnum() and self.shares.is_finite()):
            raise ValueError(f"a holding the desk cannot trust: {self}")

    @property
    def name(self) -> str:
        """What it is compared under: the same symbol in another currency is another thing."""
        return f"{self.symbol} {self.kind} {self.currency}"


@dataclass(frozen=True)
class Resting:
    """An order the broker lists as open, whoever placed it. Whether the broker is working
    it, and for how many shares, is its state: an order refused or part done is listed too."""

    broker_id: str  #: the broker's own lasting id for the order
    number: str  #: the order's number at the client that placed it: that client cancels it by it
    client: str  #: the client id that placed it
    account: str
    symbol: str
    action: str
    shares: Decimal
    kind: str  #: "STP" a stop, "MKT" at the market; "STP DAY" (and so on) a stop that will lapse
    contract: str  #: the broker's own number for what it would trade
    ref: str  #: the reference it was placed under: on the desk's own, the desk's order id
    state: str  #: the broker's word for where it stands: "PreSubmitted", "Inactive"
    left: Decimal  #: the shares still to be done, as that state gives them
    level: Decimal | None  #: the price a stop ("STP") goes at, in the broker's unit; else None

    def __post_init__(self) -> None:
        if self.action not in ("BUY", "SELL"):
            raise ValueError(f"order {self.broker_id}: {self.action!r} neither buys nor sells")


@dataclass(frozen=True)
class Account:
    """The paper account as the broker gave it at one moment."""

    holdings: tuple[Holding, ...]
    orders: tuple[Resting, ...]


@dataclass(frozen=True)
class Apart:
    """THE DESK'S SHARE of an account that conformance trades beside it: the holdings (by
    Holding.name) the desk held when the run began, and the orders of the desk's side (SIDE:
    its own client's and the zoo's)."""

    holdings: frozenset[str]

    def without(self, account: Account) -> Account:
        """The account less the desk's share: what is left is the process's own to judge."""
        orders = tuple(o for o in account.orders if o.client not in SIDE)
        return Account(tuple(h for h in account.holdings if h.name not in self.holdings), orders)


@dataclass(frozen=True)
class Door:
    """WHO A CONVERSATION WITH THE GATEWAY IS: the client id it starts as, and the desk's share
    of the account, if the process has put one apart. Each caller builds its own and passes it
    down with the connection, so two callers in one process never see each other's."""

    client: int
    apart: Apart | None = None
    shadow: bool = False  #: the shadow desk's: refused before it can reach the account

    def opened(self) -> Door:
        """This door, if it may reach the paper account; a shadow's is refused by name."""
        if self.shadow:
            raise Shadowed(f"client {self.client}'s door is the shadow desk's: it never dials")
        return self


def message(*fields: object) -> bytes:
    """One message for the gateway: its length, then each field ended by a zero byte."""
    body = "".join(f"{field}\0" for field in fields).encode()
    return struct.pack(">I", len(body)) + body


def receive(wire: BinaryIO) -> list[str]:
    """The gateway's next message, as its fields."""
    head = wire.read(4)
    size = struct.unpack(">I", head)[0] if len(head) == 4 else 0
    try:
        body = wire.read(size)
    except TimeoutError:
        if isinstance(wire, _Deadline):
            wire.kept = head + wire.kept  # the silence cut the message: all of it is read again
        raise
    if len(head) < 4 or len(body) < size:
        raise Disconnected("the gateway hung up before its answer was whole")
    fields = body.decode().split("\0")[:-1]
    if not fields:
        raise ValueError("a message from the gateway cut short: it names no kind")
    return fields


def _news(fields: list[str], sent: bool) -> None:
    """The gateway's news by its table: passed over, Disconnected, or a fault in its words."""
    code, words = fields[3], fields[4]
    meant = ANSWERS.get(code)
    if meant is None and code == "399" and words.lower().startswith("warning"):
        meant = Kind.FEED  # IBKR's own order warning, told by its words
    if code == "162" and OTHER_ADDRESS in words:
        meant = Kind.SECOND_LOGIN  # no data only because another login holds the session
    if meant is Kind.FEED and code not in FEED_UNTOLD:
        sys.stderr.write(f"the gateway warns {code}: {words}; read past\n")
    if meant in (Kind.FEED, Kind.CANCELLED):
        return
    if meant is Kind.LINK_BACK and not sent:
        sys.stderr.write(f"the gateway says {code}: {words}; nothing was sent, reading on\n")
    elif meant in (Kind.LINK_DOWN, Kind.LINK_BACK):
        raise Disconnected(f"the gateway says {code}: {words}")
    else:
        what = "a code the desk's table lacks" if meant is None else meant.value
        fault = SecondLogin if meant is Kind.SECOND_LOGIN else ConnectionError
        raise fault(f"the gateway says {code}: {words} ({what})")


def other(fields: list[str], sent: bool = True) -> str:
    """A message that answers no question of the desk's, and its kind: every account it
    names must be a paper one, its news may be of the price feeds only, and a kind the desk
    does not know is refused. What the gateway tells unasked of an order as it changes (the
    order, its state, that it was cancelled, a fill under no question's number, the fill's
    fee) is passed over: a reading that asks for orders takes it as its answer, and no other
    needs it. News that the link is back (LINK_BACK) read before this connection has sent an order
    (sent False) leaves no order unknown: it is written to stderr and the reading goes on."""
    kind = fields[0]
    if len(fields) < {ACCOUNTS: 3, NEWS: 5}.get(kind, 1):
        raise ValueError(f"a message from the gateway cut short: {fields}")
    if kind == ACCOUNTS:
        for code in fields[2].split(","):
            only(code)
    elif kind == NEWS:
        _news(fields, sent)
    elif kind not in (NEWS, READY, STATUS, HOLDINGS_END, ORDERS_END, ORDER, FEE) and (
        fields[:2] != [FILL, UNASKED]
    ):
        raise ValueError(f"a message of a kind the desk does not read: {fields}")
    return kind


def _holding(fields: list[str]) -> Holding:
    if len(fields) != 16:
        raise ValueError(f"a holding of a shape the desk does not read: {fields}")
    account, symbol, kind, currency, shares = (fields[n] for n in (2, 4, 5, 11, 14))
    return Holding(only(account), symbol, kind, currency, number(shares, fields))


def _order(fields: list[str], states: Mapping[str, tuple[str, Decimal]]) -> Resting:
    """Only the head of the message is read: the line, the order and who placed it, and a
    stop's level. It stands where the broker last said (states, by its ids): one it told no
    state of is no order the desk can read, nor is one under no id of the broker's, for by
    that id one order is told from another."""
    if len(fields) < 26 or not (fields[25].isascii() and fields[25].isdigit() and int(fields[25])):
        raise ValueError(f"an order of a shape the desk does not read, or under no id: {fields}")
    its, contract, symbol, action, shares, kind, level, lasts, account, ref, client, broker_id = (
        fields[n] for n in (1, 2, 3, 13, 14, 15, 17, 18, 20, 23, 24, 25)
    )
    if kind == "STP" and lasts != "GTC":  # it will lapse: its own kind, no stop to protect by
        kind = f"{kind} {lasts}"
    head = (broker_id, its, client, only(account), symbol, action, number(shares, fields), kind)
    if broker_id not in states:
        raise ValueError(f"an order the broker told no state of, by its id for it: {broker_id}")
    at = LEVEL_DIGITS.plus(number(level, fields)) if kind == "STP" else None
    return Resting(*head, contract, ref, *states[broker_id], at)


def _state(fields: list[str]) -> tuple[str, tuple[str, Decimal]]:
    """Where an order stands, under the broker's own id for it: the broker's word, and the
    shares still to be done."""
    if len(fields) != 12:
        raise ValueError(f"an order's state of a shape the desk does not read: {fields}")
    return fields[6], (fields[2], number(fields[4], fields))


def start(wire: BinaryIO, send: Send, door: Door | None = None) -> int:
    """Open a conversation: offer the one version, start as the door's client, and read
    until the gateway is ready and has named its accounts, all paper. Nothing is asked
    before. It gives the number the gateway, ready, takes this client's next order under."""
    offer = f"v{VERSION}".encode()
    send(b"API\0" + struct.pack(">I", len(offer)) + offer)
    greeting = receive(wire)
    if len(greeting) != 2 or greeting[0] != VERSION:
        raise ValueError(f"the gateway greeted with {greeting}; the desk reads {VERSION} only")
    send(message(START, 2, (door or Door(DESK)).opened().client, ""))
    told: dict[str, list[str]] = {}
    while not {ACCOUNTS, READY} <= told.keys():
        fields = receive(wire)
        told[other(fields, sent=False)] = fields
    ready = told[READY]
    if len(ready) != 3 or not (ready[2].isascii() and ready[2].isdigit()):
        raise ValueError(f"the gateway is ready with no number for the next order: {ready}")
    return int(ready[2])


def converse(wire: BinaryIO, send: Send, door: Door | None = None) -> Account:
    """Read the account over an open connection: once it is started, ask for every holding
    and every open order, reading until the gateway says both lists are whole. Each order
    is then read with the state the broker last told of it, wherever in the answer it came.
    One told more than once is one order, by the broker's id for it, as last told: the gateway
    tells an order again, unasked, as it settles it (seen of a real stop, 14 November 2026)."""
    start(wire, send, door)
    send(message(ASK_HOLDINGS, 1) + message(ASK_ORDERS, 1))
    holdings: list[Holding] = []
    orders: list[list[str]] = []
    states: dict[str, tuple[str, Decimal]] = {}
    whole: set[str] = set()
    said: list[tuple[datetime, list[str]]] = []
    while not {HOLDINGS_END, ORDERS_END} <= whole:
        try:
            fields = receive(wire)
        except TimeoutError as silent:  # no end: what the broker did send is kept, with its times
            for at, heard in said:
                silent.add_note(f"{at:%H:%M:%S.%f} {'|'.join(heard)}")
            raise
        said.append((datetime.now(UTC), fields))
        if fields[0] == HOLDING:
            holdings.append(_holding(fields))
        elif fields[0] == ORDER:
            orders.append(fields)
        elif fields[0] == STATUS:
            states.update([_state(fields)])
        else:
            whole.add(other(fields))
    told = {order.broker_id: order for order in (_order(fields, states) for fields in orders)}
    return Account(tuple(holdings), tuple(told.values()))


def _drain(link: socket.socket) -> None:
    """Read the gateway's last news to its close, giving it CLOSE_SECONDS in all."""
    end = time.monotonic() + CLOSE_SECONDS
    while (left := end - time.monotonic()) > 0:
        link.settimeout(left)
        if not link.recv(
            CLOSE_BYTES
        ):  # the socket, not the file: a file that timed out reads no more
            return


@dataclass(frozen=True)
class Slow(Generic[T]):
    """A conversation the gateway answers slowly (a bars question): its talk, and how long `dial`
    waits at each step of it. Any other talk waits SECONDS."""

    talk: Callable[[BinaryIO, Send], T]
    seconds: float = HISTORY_SECONDS

    def __call__(self, wire: BinaryIO, send: Send) -> T:
        """Hold the talk."""
        return self.talk(wire, send)


class Spent(TimeoutError):
    """The conversation's whole time limit is gone: no further wait can help, unlike a step's
    silence, which a caller may wait out."""


class _Deadline:
    """The gateway's wire under one overall time limit: each read waits only what is left of it,
    so news that trickles in never holds it open past `seconds` in all (pattern 24)."""

    def __init__(self, link: socket.socket, step: float, limit: float) -> None:
        self.link, self.step = link, step
        self.limit, self.end = limit, time.monotonic() + limit
        self.kept = b""  # bytes read so far of a read a silence cut short: the next read goes on

    def _spent(self) -> Spent:
        return Spent(f"the overall time limit of the conversation, {self.limit:g} s, is spent")

    def read(self, size: int) -> bytes:
        """Read `size` bytes (fewer only at the gateway's close), each raw read waiting only
        what is left of the one limit. A step's silence raises `TimeoutError` with every byte
        read kept, so asking again goes on from them (a `makefile` reader is dead after one)."""
        while len(self.kept) < size:
            if (left := self.end - time.monotonic()) <= 0:
                raise self._spent()
            self.link.settimeout(min(left, self.step))
            try:
                chunk = self.link.recv(size - len(self.kept))
            except TimeoutError as silent:
                if left > self.step + 0.001:  # a step's silence, a millisecond of limit to spare
                    raise
                raise self._spent() from silent  # the wait was cut to the limit's edge
            if not chunk:
                break
            self.kept += chunk
        got, self.kept = self.kept[:size], self.kept[size:]
        return got


SLOWEST: dict[str, tuple[float, float]] = {}  # kind of call -> (slowest answer s, its limit s)


def slowing() -> dict[str, float]:
    """Each kind of call whose slowest answer so far passed half its time limit, with that time:
    a broker that is slowing is seen before a call fails."""
    return {kind: took for kind, (took, limit) in SLOWEST.items() if took * 2 > limit}


def _timed(talk: Callable[[BinaryIO, Send], T], took: float, limit: float) -> None:
    """Keep the slowest answer of this kind of call."""
    kind = getattr(getattr(talk, "talk", talk), "__qualname__", repr(talk))
    if took >= SLOWEST.get(kind, (0.0, limit))[0]:
        SLOWEST[kind] = (took, limit)


def dial(talk: Callable[[BinaryIO, Send], T], seconds: float | None = None) -> T:
    """Hold one conversation with the gateway, waiting seconds at each step for it to speak.
    It dials the paper port and no other. A conversation that went well ends only when the
    gateway has closed its side: the desk shuts its own and reads on to the end, so the client
    id is free when the next conversation asks for it (IBKR 326 'already in use', 1 Dec). The
    knock always waits SECONDS; `seconds` (SECONDS unless given) is the wait at each step after.
    Every talk also ends at one overall limit, given one way: `Slow.seconds` (a stream held open
    for hours, a bars question), else FILL_SECONDS + SECONDS. An ending leaves as its own kind:
    `Spent` (the limit), `TimeoutError` (a step's silence), `Disconnected` (the gateway's close)."""
    if seconds is None:
        seconds = talk.seconds if isinstance(talk, Slow) else SECONDS
    limit = talk.seconds if isinstance(talk, Slow) else max(seconds, FILL_SECONDS + SECONDS)
    if PORT == 4002 and "pytest" in sys.modules and socket.create_connection.__module__ == "socket":
        raise RuntimeError("unit tests never dial the broker: stub socket.create_connection")
    began = time.monotonic()
    with socket.create_connection((HOST, PORT), timeout=SECONDS) as link:
        link.settimeout(seconds)
        try:
            answer = talk(cast(BinaryIO, _Deadline(link, seconds, limit)), link.sendall)
            _timed(talk, time.monotonic() - began, limit)
            with contextlib.suppress(OSError):  # reason: a reset or silence never loses the answer
                link.shutdown(socket.SHUT_WR)
                _drain(link)
            return answer
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError) as dropped:
            raise Disconnected(f"the link dropped mid-conversation: {dropped!r}") from dropped
        except TimeoutError as silent:
            name = getattr(getattr(talk, "talk", talk), "__qualname__", repr(talk))
            ended = Spent if isinstance(silent, Spent) else TimeoutError
            late = ended(f"{name} waited {seconds:g} s at each step: {silent}")
            for note in getattr(silent, "__notes__", ()):  # what was heard before the silence
                late.add_note(note)
            raise late from silent


def waiting(seconds: float | None) -> dict[str, float]:
    """The wait a reading was given as dial's keyword, none when it was given none."""
    return {} if seconds is None else {"seconds": seconds}


def read(door: Door, seconds: float | None = None) -> Account:
    """The paper account as the gateway gives it now, as the door's client; less the desk's
    share if the door has put one apart."""
    account = whole(door, **waiting(seconds))
    return account if door.apart is None else door.apart.without(account)


def whole(door: Door | None = None, seconds: float | None = None) -> Account:
    """The paper account as the gateway gives it now, every holding and every order."""
    opened = (door or Door(DESK)).opened()
    return dial(lambda wire, send: converse(wire, send, opened), **waiting(seconds))


def _five(fields: list[str]) -> Five:
    """One bar of an answer: the second it starts (UTC), open, high, low, close, volume, and
    two fields the desk does not read (the average price, the trades). Prices are above nothing."""
    start, *prices, volume = fields[:6]
    opened, high, low, close = (number(price, fields) for price in prices)
    if min(opened, high, low, close) <= 0 or not volume.isascii() or not volume.isdigit():
        raise ValueError(f"a bar the desk cannot trust: {fields}")
    at = datetime.fromtimestamp(int(number(start, fields)), UTC)
    return Five(at, opened, high, low, close, int(volume))


def _asked(line: Line, contract: str, route: str) -> tuple[object, ...]:
    """The line as a question names it: the broker's number, the symbol, a share, the route."""
    return (contract, line.symbol, "STK", "", "0.0", "", "", route, "", line.currency, "", "")


def bars(
    line: Line,
    contract: str,
    route: str,
    size: str,
    seconds: int,
    read: Callable[[list[str]], T],
    door: Door | None = None,
    within: float | None = None,
) -> tuple[T, ...]:
    """THE READ-ONLY QUESTION OF BARS AT ANY SIZE: the line's bars of the last `seconds`, each
    `size` long ("1 min", "5 mins"; the last may still be forming) as the paper gateway gives
    them, oldest first, trades only, outside regular hours too, each read from its first six
    fields by `read`. contract is the broker's number for the line (desk/listing.py), route
    where it is priced. It places nothing, and it dials the paper port alone (`dial`). It ends
    within `within` seconds in all (HISTORY_SECONDS unless the caller has less to give)."""
    ask = message(
        ASK_BARS,
        1,
        *_asked(line, contract, route),
        0,
        "",
        size,
        f"{seconds} S",
        0,
        "TRADES",
        2,
        0,
        "",
    )

    def talk(wire: BinaryIO, send: Send) -> tuple[T, ...]:
        start(wire, send, door)
        send(ask)
        while (fields := receive(wire))[:2] != [BARS, "1"]:
            other(fields)
        count = fields[4] if len(fields) > 4 else ""  # after the request's number and its span
        if not (count.isascii() and count.isdigit()) or len(fields) != 5 + 8 * int(count):
            raise ValueError(f"bars of a shape the desk does not read: {fields}")
        return tuple(read(fields[n : n + 6]) for n in range(5, len(fields), 8))

    try:
        return _asked_price(Slow(talk, HISTORY_SECONDS if within is None else within))
    except TimeoutError as silent:
        ended = Spent if isinstance(silent, Spent) else TimeoutError
        raise ended(f"{line.symbol}: no bars answer: {silent}") from silent


def _trade(value: str) -> tuple[datetime, Decimal, int] | None:
    """One RTVolume entry, 'price;size;millisecond moment;...', as a trade (moment UTC, price,
    size); an entry with no price (the gateway sends ';0E-16;...' too) is no trade: None."""
    parts = value.split(";")
    if len(parts) < 3:
        raise ValueError(f"a trade of a shape the desk does not read: {value!r}")
    price, size, moment = parts[:3]
    if price in ("", UNSET_PRICE) or number(price, parts) <= 0:
        return None
    when = datetime.fromtimestamp(int(number(moment, parts)) / 1000, UTC)
    return when, number(price, parts), int(number(size, parts))


def newest(
    line: Line, contract: str, route: str, count: int, door: Door | None = None
) -> tuple[Five, ...]:
    """The line's newest `count` five-minute bars: `bars` at that size."""
    if not 0 < count <= 288:
        raise ValueError(f"{line.symbol}: {count} bars is not a day of five-minute bars or less")
    return bars(line, contract, route, "5 mins", count * 300, _five, door)


@dataclass(frozen=True)
class Live:
    """A line's live prices (None: none given), whence and when received."""

    bid: Decimal | None
    ask: Decimal | None
    last: Decimal | None
    received: datetime
    source: str


PRICE_TICKS = {"1": "bid", "2": "ask", "4": "last"}  #: the price ticks of a snapshot read


def quote(
    line: Line, contract: str, route: str, clock: Callable[[], datetime], door: Door | None = None
) -> Live:
    """THE READ-ONLY QUESTION OF A LIVE PRICE: a snapshot of bid, ask and last, stamped with
    source and arrival; a line with no price is refused by name."""

    def talk(wire: BinaryIO, send: Send) -> dict[str, Decimal]:
        start(wire, send, door)
        send(message(ASK_TRADES, 11, 1, *_asked(line, contract, route), 0, "", 1, 0, ""))
        got: dict[str, Decimal] = {}
        while (fields := receive(wire))[:1] != ["57"]:  # 57: the snapshot is whole
            if fields[0] == "1" and fields[3] in PRICE_TICKS and number(fields[4], fields) > 0:
                got[PRICE_TICKS[fields[3]]] = number(fields[4], fields)
            elif fields[0] not in ("1", "2"):
                other(fields)
        return got

    if not (got := _asked_price(Slow(talk, SECONDS))):
        raise ValueError(f"{line.symbol}: the paper broker gave no live price")
    return Live(got.get("bid"), got.get("ask"), got.get("last"), clock(), "IBKR paper broker")


def named(
    held: Mapping[str, int], entries: Iterable[tuple[str, Decimal]], saying: str
) -> tuple[str, ...]:
    """The desk's book against a broker's entries by the desk's one rule (book.differences),
    each difference named in words, saying first what the entries are; and it is said when
    the broker gives a name in more than one entry."""
    rows = list(entries)
    given = Counter(name for name, _ in rows)
    several = {name: f" in one of {n} entries" for name, n in given.items() if n > 1}
    return tuple(
        f"{d.name}: {saying} {d.broker}{several.get(d.name, '')}, the desk's book {d.book}"
        for d in book.differences(held, rows)
    )


def differences(
    account: Account, held: Mapping[str, int], lines: Iterable[Line]
) -> tuple[str, ...]:
    """Every way the paper account's holdings differ from the desk's book, each named in
    words; none, and it holds what the book holds. held is the book (book.positions). The
    door gives the desk's one rule each holding under its symbol, kind and currency, so the
    same name in another currency is another thing. A line the book holds and the desk was not
    given (it has left the master) has no currency to tell its holding by: it is always named,
    with the broker's entries under its name as given, never matched and never read as none.
    The orders resting on the account are named by the day's check (desk/clearance.py)."""
    known = {line.symbol: line for line in lines}
    ours = {own(known[symbol]): shares for symbol, shares in held.items() if symbol in known}
    lost = {symbol: list[str]() for symbol in sorted(held.keys() - known.keys())}
    rows = list[tuple[str, Decimal]]()
    for h in account.holdings:
        if h.symbol in lost:
            lost[h.symbol].append(f"{h.name} {h.shares}")
        else:
            rows.append((h.name, h.shares))
    return (
        *named(ours, rows, "the broker holds"),
        *(
            f"{symbol}: the desk's book holds {held[symbol]} and the desk was given no such line; "
            f"the broker's entries under the name: {', '.join(entries) or 'none'}"
            for symbol, entries in lost.items()
        ),
    )


def covered(account: Account, contract: object, client: int, held: Iterable[str]) -> Decimal:
    """THE SHARES ONE SIDE'S STOPS COVER on a contract: what the client id's resting stops to
    sell (in a state of held) still have to sell, so the other side's uncovered shares are the
    line's held less this."""
    states = frozenset(held)
    return sum(
        (
            o.left
            for o in account.orders
            if o.contract == contract and o.client == str(client) and o.state in states
            if (o.action, o.kind) == ("SELL", "STP")
        ),
        Decimal(0),
    )


def uncovered(
    account: Account, contract: object, shares: Decimal, other: int, held: Iterable[str]
) -> Decimal:
    """THE SHARES A SIDE'S STOP IS FOR on a contract: the line's shares less what the other
    side's (client id other) resting sell stops cover, never below nothing. The one home of
    this sum, for the stop's move and the restart alike."""
    return max(shares - covered(account, contract, other, held), Decimal(0))


def own(line: Line) -> str:
    """The name a holding of the desk's line goes under (Holding.name): a share or a fund,
    in the line's currency."""
    return f"{line.symbol} STK {line.currency}"


if __name__ == "__main__":
    from desk import conformance  #: the command's home; it imports this module, so only here

    sys.exit(conformance.main(sys.argv[1:]))
