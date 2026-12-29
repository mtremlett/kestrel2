"""drills - THE RESTART, THE LOST BROKER LINK AND GO FLAT, each rehearsed on a throwaway practice
desk at the pretend broker and dated on the desk's record (RB-1138), for the A-GATE to see all are
fresh. In the first the desk dies once the broker has its buy and finds the link broken as it
starts again; in the second the link drops before the buy arrives; each is asked again through the
desk's one send. In the third a holding sees the go-flat flag and the desk's own go-flat steps.
Only a drill that kept every promise gets a line; the record is only added to."""

from __future__ import annotations

from contextlib import suppress
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

from desk import book, goflat, venues
from desk.broker import Crash, Fault, Pretend
from desk.lines import TRADED, Line
from desk.orders import Order, Refused, Settings
from desk.store import Bar

DRILLS_KEPT = "drills_kept.csv"  #: beside the desk's records: the day, then the drill's name
DRILL_ASKS = 3  #: the desk's next steps after the fault: the link's, the buy's and one more
FLAT_STEPS = 10  #: the go-flat steps lived, one a minute of an open market
#: the ways the send path ends a drill early
DIED = (book.Alarm, Refused, Crash, OSError, RuntimeError, ValueError, LookupError)


def rehearse(root: Path, at: datetime) -> list[str]:
    """Every drill tried: each that kept every promise is added to the record under at's day.
    Each broken one is told in words, with no line; none broken gives an empty list."""
    broken = []
    for name, tried in DRILLS:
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
