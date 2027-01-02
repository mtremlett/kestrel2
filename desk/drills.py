"""drills - THE RESTART, THE LOST BROKER LINK AND GO FLAT, each rehearsed on a throwaway practice
desk at the pretend broker and dated on the desk's record (RB-1138), for the A-GATE to see all are
fresh. In the first the desk dies once the broker has its buy and finds the link broken as it
starts again; in the second the link drops before the buy arrives; each is asked again through the
desk's one send. In the third a holding sees the go-flat flag and the desk's own go-flat steps.
A SECOND LOGIN is rehearsed beside those three, which alone are the A-GATE's: a price
is refused, a buy meets the paper account's own clearing, and goes once it is over.
Only a drill that kept every promise gets a line; the record is only added to."""

from __future__ import annotations

from contextlib import suppress
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NoReturn
from unittest.mock import patch

from desk import book, clearance, goflat, kill, listing, paper, placing, venues
from desk.broker import Crash, Fault, Pretend, Report
from desk.lines import TRADED, Line
from desk.listing import Listing
from desk.orders import Order, Refused, Sale, Settings
from desk.store import Bar

DRILLS_KEPT = "drills_kept.csv"  #: beside the desk's records: the day, then the drill's name
DRILL_ASKS = 3  #: the desk's next steps after the fault: the link's, the buy's and one more
FLAT_STEPS = 10  #: the go-flat steps lived, one a minute of an open market
#: the broker's two ways of saying another login holds the session: code and words
OTHER_LOGIN = (
    ("162", f"Trading TWS session is {paper.OTHER_ADDRESS}"),
    ("10197", "No market data during competing live session"),
)
#: the ways the send path ends a drill early
DIED = (book.Alarm, Refused, Crash, OSError, RuntimeError, ValueError, LookupError)


def rehearse(root: Path, at: datetime) -> list[str]:
    """Every drill tried: each that kept every promise is added to the record under at's day.
    Each broken one is told in words, with no line; none broken gives an empty list."""
    broken = []
    for name, tried in (*DRILLS, *NOT_GATE):
        try:
            with TemporaryDirectory() as scratch:
                lost = [p for p, kept in tried(Path(scratch), at).items() if not kept]
        except DIED as died:  #: told as a broken drill; the night goes on
            lost = [f"it died: {type(died).__name__}: {died}"]
        if lost:
            broken.append(f"DRILL BROKEN, {name}: {'; '.join(lost)}.")
            continue
        keep(root, at, name)
    return broken


def keep(root: Path, at: datetime, name: str) -> None:
    """One drill that kept its promises, dated on the desk's record, which only grows."""
    root.mkdir(parents=True, exist_ok=True)
    with (root / DRILLS_KEPT).open("a", encoding="utf-8") as record:
        record.write(f"{at.date().isoformat()},{name}\n")


def _tried(fault: Fault, desk: Path, at: datetime) -> dict[str, bool]:
    """One buy through the fault and asked again; each promise, and whether it was kept."""
    line, today = Line("DRILL", "LSE", "GBP", 1), at.date()
    bar = Bar(today, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    broker, room = Pretend({line: (bar,)}, {line.symbol: fault}), Settings(Decimal(10_000))
    buy = Order("drill-buy", line, 10, Decimal(50), Decimal(1), Decimal(45), session=today)
    broker.open(today)
    with suppress(Crash):  #: the practice desk dies here
        book.send(desk, broker, buy, room)
    for _ in range(DRILL_ASKS):
        book.send(desk, broker, buy, room)
    held = ((line.symbol, buy.quantity),)
    return {
        "the broker received the buy once": broker.submitted() == (buy.order_id,),
        "the shares held are those ordered": broker.holdings() == held,
        "the desk's book says the same": book.positions(desk) == dict(held),
        "the stop rests for them all": broker.stops() == held,
    }


def _flat(desk: Path, at: datetime) -> dict[str, bool]:
    """A holding under its stop sees the go-flat flag and lives the desk's own go-flat steps;
    each promise, and whether it was kept."""
    held, new = [x for x in TRADED if (x.venue, x.currency) == ("LSE", "GBP")][:2]
    before, opened = _open_market(held.venue, at)
    bar = partial(Bar, open=Decimal(50), high=Decimal(51), low=Decimal(49), close=Decimal(51))
    bars = tuple(bar(day=day, volume=1) for day in (before, opened.date()))
    broker, room = Pretend({held: bars, new: bars}, {}), Settings(Decimal(10_000))

    def buy(order_id: str, line: Line, day: date) -> Order:
        return Order(order_id, line, 10, Decimal(50), Decimal(1), Decimal(45), session=day)

    broker.open(before)
    book.send(desk, broker, buy("drill-flat-held", held, before), room)
    under_stop = broker.holdings() == broker.stops() == ((held.symbol, 10),)
    broker.open(opened.date())
    (desk / goflat.FLAG).touch()
    for minute in range(FLAT_STEPS):
        goflat.step(desk, broker, room, opened + timedelta(minutes=minute))
    left = [n for _, n in (*broker.holdings(), *broker.stops()) if n]
    refusal = ""
    try:
        book.send(desk, broker, buy("drill-flat-buy", new, opened.date()), room)
    except Refused as refused:
        refusal = str(refused)
    return {
        "go flat sold every share held": under_stop and not any(book.positions(desk).values()),
        "no share and no stop is left at the practice broker": under_stop and not left,
        "after go flat a new buy was refused": goflat.BY in refusal,
    }


class _Passed(Exception):
    """The paper account's clearing let an order by."""


class _Cleared(Pretend):
    """The pretend broker, each order first put through the paper account's own clearing."""

    def __init__(self, bars: dict[Line, tuple[Bar, ...]], account: placing.Paper) -> None:
        super().__init__(bars, {})
        self._account = account

    def place(self, order: Order | Sale) -> Report:
        """The paper account's send up to its first reading after clearing; then this broker's."""

        def reading(*_: object) -> NoReturn:
            raise _Passed

        with patch.object(paper, "read", reading), suppress(_Passed):
            self._account.place(order)
        return super().place(order)


def _priced(line: Line, *said: tuple[str, str]) -> None:
    """One price question, the gateway's answer stood in for: refused as said, or answered."""

    def gateway(*_: object) -> tuple[()]:
        for code, words in said:
            paper.other([paper.NEWS, "2", "1", code, words], False)  #: the door's own table
        return ()

    with patch.object(paper, "dial", gateway), suppress(paper.SecondLogin):
        paper.bars(line, "1", "LSEETF", "1 min", 60, tuple)


def _second_login(scratch: Path, at: datetime) -> dict[str, bool]:
    """A price is refused for another login, each way the broker says it, and a buy is tried;
    then a price is answered and the same buy is sent. Each promise, and whether it was kept."""
    line, desk = Line("DRILL", "LSE", "GBP", 1), scratch / "desk"
    before, now = _open_market(line.venue, at)
    bar = partial(Bar, open=Decimal(50), high=Decimal(51), low=Decimal(49), close=Decimal(51))
    listed = {line.symbol: Listing(line, "1", "LSEETF", 1, ((Decimal(0), Decimal("0.01")),))}
    door = paper.Door(paper.DESK)
    bars = tuple(bar(day=day, volume=1) for day in (before, now.date()))
    broker = _Cleared({line: bars}, placing.Paper(listed, desk, lambda: now, door))
    buy = Order("drill-login", line, 10, Decimal(50), Decimal(1), Decimal(45), session=before)
    room = Settings(Decimal(10_000))
    kill.drill(desk, now)
    empty = paper.Account((), ())
    listing_, reading = (
        patch.object(listing, "kept", lambda *_: listed),
        patch.object(paper, "read", lambda *_: empty),
    )
    with listing_, reading:
        clearance.check(desk, now, door)  #: the practice desk's day, checked clean
    broker.open(now.date())

    def send() -> str:
        """The desk's one send of the buy: why it was refused, or nothing."""
        with patch.object(paper, "dial", lambda *_: None):  #: the gateway says it is ready
            try:
                book.send(desk, broker, buy, room)
            except Refused as refused:
                return str(refused)
        return ""

    kept: dict[str, bool] = {}
    #: the whole process's memory of a refused price is set aside, and put back however it ends
    with patch.object(paper, "_PRICES_REFUSED", []):
        for code, words in OTHER_LOGIN:
            _priced(line, (code, words))
            held = words in send() and not broker.submitted()
            kept[f"no buy went while another login held the session (code {code})"] = held
        _priced(line)
        refusal = send()
        once = not refusal and broker.submitted() == (buy.order_id,)
        kept[f"the buy went once the login was over ({refusal or 'sent'})"] = once
    return kept


def _open_market(venue: str, at: datetime) -> tuple[date, datetime]:
    """When the go-flat steps start: at, if the venue stays open for all of them, else its next
    open; and the session before that day, on which the rehearsal buys."""
    days = venues.sessions(venue, at.date() - goflat.DAYS, at.date() + goflat.DAYS)
    last = at + timedelta(minutes=FLAT_STEPS - 1)
    if venues.open_at(venue, at) and venues.open_at(venue, last):
        now = at
    else:
        opens = (venues.hours(venue, d).open for d in days if d >= at.date())
        now = next(o for o in opens if o > at)
    return max(d for d in days if d < now.date()), now


DRILLS = (
    ("restart", partial(_tried, Fault.RESTART)),
    ("lost broker link", partial(_tried, Fault.DISCONNECT)),
    ("go flat", _flat),
)
#: rehearsed and dated with them, and no drill the A-GATE asks
NOT_GATE = (("second login", _second_login),)
