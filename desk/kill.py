"""kill - THE KILL SWITCH (EMG-02): one command, and the desk sends no new order, the broker
cancels every order of the desk's still working, and the desk says so. The stops resting at
the broker stay: nothing held is left unprotected. THE DRILL pulls the switch for real on a
rehearsal desk at the pretend broker, and GOES FLAT on another, which must end with nothing
held; only a drill that kept every promise goes on the record."""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

from desk import book, goflat, venues
from desk.book import Switch
from desk.broker import Broker, Crash, Fault, Pretend
from desk.lines import TRADED, Line
from desk.orders import Order, Refused, Sale, Settings
from desk.store import Bar

DRILL_DAYS = 31  #: a drill counts on its own day and this many after: one a month (EMG-02)
KILL_USAGE = 'python -m desk.kill RECORDS release "WHY"'
Clock = Callable[[], datetime]
_now: Clock = partial(datetime.now, UTC)


class Failed(Exception):
    """A drill of the kill switch broke a promise: it is not on the record as a drill."""


@dataclass(frozen=True)
class Killed:
    """What the desk says once the switch is pulled."""

    at: datetime
    why: str
    cancelled: tuple[str, ...]  #: the working orders the broker cancelled, by the desk's ids
    held: tuple[tuple[str, int], ...]  #: the book: each line still held, and its shares
    differ: tuple[str, ...]  #: the lines on which the book is not the broker's, stops included

    def words(self) -> str:
        """One message, in plain English, for whoever must be told."""
        names = f": {', '.join(self.cancelled)}" if self.cancelled else ""
        held = ", ".join(f"{symbol} {shares}" for symbol, shares in self.held) or "nothing"
        agree = (
            f"The book is NOT the broker's on {', '.join(self.differ)}: its shares, or its stop."
            if self.differ
            else "The book is the broker's, and each line held is under its stop there."
        )
        return (
            f"KILL SWITCH ON since {self.at:%Y-%m-%d %H:%M} UTC ({self.why}). The desk sends no "
            f"order until it is released. The broker cancelled {len(self.cancelled)} still "
            f"working{names}. Still held: {held}. {agree}"
        )


def pull(root: Path, broker: Broker, at: datetime, why: str) -> Killed:
    """THE ONE COMMAND. The switch goes on the record first, so the send path sends nothing
    from then on even if the broker cannot be reached; then the broker cancels what is still
    working; then the book is set against the broker's. A broker that cannot answer is an
    error raised, with the switch on. Pulled again, it does all of it again; pulled with no
    reason it still stops the desk, and says none was given."""
    why = why.strip() or "no reason given"
    book.turn(root, Switch.ON, at, why)
    cancelled = book.cancel_all(root, broker, at.date())
    differ = book.reconcile(root, broker)
    return Killed(at, why, cancelled, tuple(book.positions(root).items()), differ)


def release(root: Path, at: datetime, why: str) -> None:
    """The switch turned off, so the desk sends again: the operator's act alone, with his
    reason, which is never empty. Nothing in the desk calls it for itself."""
    if not why.strip():
        raise ValueError(f"no reason given to release the kill switch at {at}: give his words")
    if book.killed(root) is None:
        raise ValueError(f"the kill switch is not on: nothing to release at {at} for {why!r}")
    book.turn(root, Switch.OFF, at, why)


def drill(root: Path, at: datetime) -> tuple[str, ...]:
    """THE DRILL: every promise of the switch and of go flat, each tried on its own rehearsal
    desk at the pretend broker. If all were kept the drill goes on this desk's record, dated,
    and they are named; one broken is an error naming it, and no drill is recorded."""
    with TemporaryDirectory() as scratch:
        promises = _rehearse(Path(scratch), at)
    with TemporaryDirectory() as scratch:
        promises |= _rehearse_flat(Path(scratch), at)
    broken = [promise for promise, kept in promises.items() if not kept]
    if broken:
        raise Failed(f"the kill switch's drill at {at:%Y-%m-%d %H:%M} UTC broke: {broken}")
    book.turn(root, Switch.DRILLED, at, "; ".join(promises))
    return tuple(promises)


def drilled(root: Path, day: date) -> bool:
    """A drill that kept every promise is on the record, made on day or in the DRILL_DAYS
    before it. The paper lane sends no order without one."""
    return any(
        to is Switch.DRILLED and 0 <= (day - at.date()).days <= DRILL_DAYS
        for at, to, _ in book.switch(root)
    )


def main(argv: Sequence[str], clock: Clock = _now) -> int:
    """HIS TYPED RELEASE (KILL_USAGE): the switch turned off in his words, then its whole record
    and whether a drill is on it this month. Off already, or no reason: 1, the refusal said."""
    match argv:
        case [root, "release", why]:
            done, words = _released(Path(root), clock(), why)
        case _:
            raise SystemExit(KILL_USAGE)
    sys.stdout.write(f"{words}\n")
    return int(not done)


def _released(root: Path, at: datetime, why: str) -> tuple[bool, str]:
    """The release done, and the switch's record with its drill; or the refusal, folder named."""
    try:
        release(root, at, why)
    except ValueError as refused:
        return False, f"NOT RELEASED in {root}: {refused}"
    turns = book.switch(root)
    record = (f"{on:%Y-%m-%d %H:%M} UTC  {to.value:<7}  {said}" for on, to, said in turns)
    drill = "A" if drilled(root, at.date()) else "The record holds no"
    month = f"drill in the {DRILL_DAYS} days to {at:%Y-%m-%d}: paper sends no order without one"
    return True, "\n".join((*record, f"{drill} {month}"))


def _rehearse(desk: Path, at: datetime) -> dict[str, bool]:
    """A desk that holds one line under its stop and died leaving a second order working;
    the switch is pulled, two orders are tried, the next market opens, and it is released.
    Each promise, and whether it was kept."""
    held, working, new = (Line(f"DRILL{n}", "LSE", "GBP", 1) for n in (1, 2, 3))
    today, room = at.date(), Settings(Decimal(10_000))
    days = (today, today + timedelta(days=1))
    bars = tuple(Bar(day, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1) for day in days)
    broker = Pretend({line: bars for line in (held, working, new)}, {working.symbol: Fault.STRAND})

    def buy(order_id: str, line: Line) -> Order:
        return Order(order_id, line, 10, Decimal(50), Decimal(1), Decimal(45), session=today)

    broker.open(today)
    book.send(desk, broker, buy("drill-held", held), room)
    with suppress(Crash):  #: the rehearsal's desk dies here, its order left working
        book.send(desk, broker, buy("drill-working", working), room)
    said = pull(desk, broker, at, "the drill")
    orders = (buy("drill-buy", new), Sale("drill-sale", held, 10, session=today))
    answers = [_answer(desk, broker, order, room) for order in orders]
    reached = broker.submitted()
    broker.open(days[1])
    still = ((held.symbol, 10),)
    after = (broker.holdings(), broker.stops(), book.reconcile(desk, broker))
    release(desk, at, "the drill is over")
    return {
        "the order left working was cancelled, and named": said.cancelled == ("drill-working",),
        "a new buy was refused, the switch given as the reason": "kill switch" in answers[0],
        "a sale was refused, the switch given as the reason": "kill switch" in answers[1],
        "nothing more reached the broker": reached == ("drill-held", "drill-working"),
        "the cancelled order never filled": after[0] == still == said.held,
        "the stop still rests for the shares held": after[1:] == (still, ()) and not said.differ,
        "the desk said so": all(word in said.words() for word in ("ON", "drill-working")),
        "released, the desk sends again": _answer(desk, broker, orders[0], room) == "sent",
    }


def _rehearse_flat(desk: Path, at: datetime) -> dict[str, bool]:
    """A desk that holds one line under its stop sees the go-flat flag, and lives the desk's
    own go-flat steps, one a minute for ten minutes of an open market. Each promise, kept?"""
    held, new = [line for line in TRADED if (line.venue, line.currency) == ("LSE", "GBP")][:2]
    before, opened = _open_market(held.venue, at)
    bar = partial(Bar, open=Decimal(50), high=Decimal(51), low=Decimal(49), close=Decimal(51))
    bars = tuple(bar(day=day, volume=1) for day in (before, opened.date()))
    broker, room = Pretend({held: bars, new: bars}, {}), Settings(Decimal(10_000))

    def buy(order_id: str, line: Line, session: date) -> Order:
        return Order(order_id, line, 10, Decimal(50), Decimal(1), Decimal(45), session=session)

    broker.open(before)
    book.send(desk, broker, buy("drill-flat-held", held, before), room)
    under_stop = broker.holdings() == broker.stops() == ((held.symbol, 10),)
    broker.open(opened.date())
    (desk / goflat.FLAG).touch()
    for minute in range(10):
        goflat.FLAT_STEP(desk, broker, room, opened + timedelta(minutes=minute))
    left = [n for _, n in (*broker.holdings(), *broker.stops()) if n]
    answer = _answer(desk, broker, buy("drill-flat-buy", new, opened.date()), room)
    return {
        "go flat sold every share held": under_stop and not any(book.positions(desk).values()),
        "go flat left no share and no stop at the practice broker": under_stop and not left,
        "after go flat a new buy was refused": goflat.BY in answer,
    }


def _open_market(venue: str, at: datetime) -> tuple[date, datetime]:
    """The moment the drill sells, at if the venue is open then, else its next open; and the
    session before that moment's day, on which the rehearsal bought."""
    days = venues.sessions(venue, at.date() - goflat.DAYS, at.date() + goflat.DAYS)
    now = at if venues.open_at(venue, at) else None
    now = now or next(o for d in days if d >= at.date() and (o := venues.hours(venue, d).open) > at)
    return max(d for d in days if d < now.date()), now


def _answer(desk: Path, broker: Broker, order: Order | Sale, room: Settings) -> str:
    """What the send path did with the order: "sent", or its refusal in its own words."""
    try:
        book.send(desk, broker, order, room)
    except Refused as refusal:
        return str(refusal)
    return "sent"


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
