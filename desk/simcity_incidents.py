"""simcity_incidents: SimCity's scenarios for the nights of 23 November, when desk-day died on
ValueError 'not the desk's records' (the live records.csv was written before the FX columns) and
keeper-live reported MISSED for a line the broker cannot define, beside a line with no bar; and
24 November, when it died on Disconnected (the gateway's 2110, as the day read the broker); and its
four data faults (R-RUNNER-336): a window cutting a history, a unit change, a rolled bar against a
held one, the hourly P&L on mixed bases."""

from __future__ import annotations

import csv
import os
import socket
import sqlite3
from collections.abc import Sequence
from contextlib import AbstractContextManager, closing, nullcontext
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import patch
from urllib.error import URLError

from desk import (
    bars,
    book,
    book_parts,
    clearance,
    command,
    conformance,
    conformance_parts,
    conformance_tape,
    day_parts,
    history_write,
    keeper,
    keeper_live,
    listing,
    live,
    messenger,
    paper,
    placing,
    placing_parts,
    pnl,
    running,
    running_notes,
    store,
    store_parts,
    venues,
)
from desk.broker import Disconnected, Fault, Fill
from desk.keeper_rotate import Kept, record
from desk.lines import LINES, YARDSTICK, Line
from desk.listing import Listing
from desk.orders import Leg, Refused, charges
from desk.paper import Resting
from desk.rollup import Candle
from desk.running_parts import UNRESTED
from desk.simcity_world import NOT_DONE, put_right
from desk.spans import Five, Timed
from desk.store import Bar
from desk.trading_hours import trading

if TYPE_CHECKING:
    from collections.abc import Callable

    from desk.simcity import _Life

OLD = "records kept before currency and interest are read, never refused, and the day goes on"
UNDEFINED = "a line the broker cannot define is untradeable, never a miss, beside one with no bar"
_NAMES = "day,profit,commission,spread,slippage,currency,uk_taxes,market,worth,counted,heat"
_FIRST = "2026-11-16,-35.95,3.76,1.85,1.85,0.55,0.00,-36.26,3675.63,2,163.15,,0"


def opening(line: Line, world: Sequence[Bar], on: date) -> list[Five]:
    """A line's price of today as the live keeper holds it: the world's open of the day, as the
    session's first five-minute bar (a conformance plan refuses a line with none)."""
    now = next(bar.open for bar in world if bar.day == on)
    return [Five(venues.hours(line.venue, on).open, *(now,) * 4, 1)]


def old_records(life: _Life, on: date) -> None:
    """A records.csv in the header written before the FX columns: read as its one record, its
    currency charge in place."""
    try:
        rows = list(csv.reader([f"{_NAMES},halted,stopped,differ", _FIRST]))
        kept = day_parts._made(rows)  # noqa: SLF001  #: read by lines: the day's file counts are the real files'
        read = [(r.day, r.profit, r.costs.currency) for r in kept] == [
            (date(2026, 11, 16), Decimal("-35.95"), Decimal("0.55"))
        ]
    except ValueError:  #: the refusal of 23 November: the promise fails, the day goes on
        read = False
    life.promise(OLD, read)
    life.live(on)


def undefined_line(life: _Life, on: date) -> None:
    """Two hours into the session the broker has no definition for one line (IDTL) and no bar for
    another (2MU). The keeper's live run names only the second as missed, the first untradeable."""
    lines = sorted((x for x in life.market if x.venue == YARDSTICK.venue), key=lambda x: x.symbol)
    if venues.sessions(YARDSTICK.venue, on, on) != (on,) or len(lines) < 2:
        life.live(on)  #: no hours, or no pair of lines, to meet it in
        return
    now = venues.hours(YARDSTICK.venue, on).open + timedelta(hours=2)
    nothing, undefined = lines[0], lines[1]

    def ask(line: Line, _at: datetime) -> tuple[Timed, ...]:
        if line == undefined:
            raise live.Untradeable(
                f"no IBKR real-time data on paper for {line.symbol}: no definition"
            )
        return ()

    hot = life.desk / "undefined-bars.db"
    words, missed = keeper_live.minute_round(hot, lines[:2], now, ask)
    named = [x for x in missed if undefined.symbol in x]
    life.promise(
        UNDEFINED,
        len(missed) == 1
        and nothing.symbol in missed[0]
        and not named
        and f"untradeable: {undefined.symbol}" in words,
    )
    life.live(on)


LINK_LOST = "a link lost as the day reads the broker ends that day by name; nothing is sent"
_2110 = "the gateway says 2110: Connectivity between Trader Workstation and server is broken."


def link_lost(life: _Life, on: date) -> None:
    """The gateway's 2110 (24 November, desk-day, Disconnected) arrives as the day reads what the
    broker holds, before any order: the day must end naming it, nothing sent;
    the link restored, the same day then runs."""
    sent = len(life.pretend.submitted())

    def broken() -> object:
        raise Disconnected(_2110)

    life.pretend.holdings = broken  # type: ignore[method-assign,assignment]  # the read fails
    try:
        life.attempt(on)
    except Disconnected as lost:  #: the day's own word that it cannot know the broker's side
        named = "2110" in str(lost)
    else:
        named = False
    finally:
        del life.pretend.holdings  # the link is restored
    life.promise(LINK_LOST, named and len(life.pretend.submitted()) == sent)
    life.live(on)


ROUND_LINK = "a link lost and restored as a round starts is a conformance ledger row naming it"
_1102 = "the gateway says 1102: Connectivity between IBKR and Trader Workstation has been restored."


def round_link(life: _Life, on: date) -> None:
    """The gateway's 2110 and then its 1102 reach a conformance round before it sends anything
    (10 December, conformance-london, Disconnected): the soak must keep its row, naming the
    link, and let the error stand; nothing is sent."""
    sent = len(life.pretend.submitted())

    def round_(_root: Path, _market: str, _clock: Callable[[], datetime]) -> tuple[bool, str]:
        try:
            raise Disconnected(_2110)
        except Disconnected as lost:
            raise Disconnected(_1102) from lost

    home = life.desk / f"round-link-{on}"
    try:
        conformance_tape.soak(home, "london", lambda: datetime.combine(on, time(), UTC), round_)
    except Disconnected:  #: the error stands: the job fails, loudly, as it must
        ledger = home / conformance_tape.LEDGER
        kept = ledger.open(encoding="utf-8") if ledger.is_file() else None
        row = " ".join(kept) if kept else ""  #: streamed: the ledger grows
    else:
        row = ""
    told = "Disconnected" in row and "1102" in row and "london" in row
    life.promise(ROUND_LINK, told and len(life.pretend.submitted()) == sent)
    life.live(on)


SLOW_REASON = (
    "a slow answer to the read of a cancelled order's reason never ends the conformance round"
)


def slow_reason(life: _Life, on: date) -> bool:
    """The gateway is slow to give a cancelled order's reason as conformance-london notes a step
    (20 November, TimeoutError: timed out): the note must be written, the reason marked unread,
    and the round go on. False on a day it cannot be set up: still owed."""
    if on not in venues.sessions(YARDSTICK.venue, on, on):
        life.live(on)  #: London keeps a holiday on a US session: no run is planned, still owed
        return False
    held = [
        x for x in life.begun(on) if x.venue == YARDSTICK.venue and x.retail and x.leverage == 1
    ]
    if not held:
        life.live(on)  #: no London line has begun: still owed
        return False
    line = held[0]
    home = life.desk / f"slow-reason-{on}"
    with bars.writing(home / keeper.HOT) as round_:
        round_.daily(line, [b for b in life.market[line] if b.day < on])
        round_.five(line, opening(line, life.market[line], on))  #: its price of today
    kept = Kept(on, datetime.combine(on, time(), UTC), 1, {}, frozenset())
    record(home / keeper.DAILY / line.venue, kept)
    refused = next(x for x in LINES if x.retail is False)
    try:
        run = conformance_parts.plan([line], refused, on, {line.currency: Decimal(1)}, "0000", home)
    except (conformance_parts.Barless, Refused):  #: no bar before, or opened under its stop
        life.live(on)  #: the plan refused the line in its own words: still owed
        return False

    def slow(_door: object) -> dict[str, str]:
        raise TimeoutError("timed out")

    rows, _, note = conformance._noted(  # noqa: SLF001  #: the round's own note, as it writes a step
        home,
        home / "trades.csv",
        run,
        {},
        lambda: datetime.combine(on, time(), UTC),
        paper.Door(conformance.CLIENT),
    )
    real = vars(conformance)["reasons"]
    vars(conformance)["reasons"] = slow  # the read times out
    try:
        note("a step", "cancelled")
        told = rows[-1][4] == "reason not read: timed out"
    except TimeoutError:  #: the round is ended by a slow reason: the promise fails
        told = False
    finally:
        vars(conformance)["reasons"] = real
    life.promise(SLOW_REASON, told)
    life.live(on)
    return True


HISTORY_CUT = (
    "the keeper's roll window starts on a Monday, so it never cuts a week of a line's history"
)
UNIT_CHANGE = "a day in pence among pounds is named a move the market did not make, and parked"
DISAGREE = "a rolled bar that disagrees with a held one is named, never written over the held"
BASES = "the hourly P&L names each figure's base, a held line's close and a bought line's buy"
DATA_FAULTS = (HISTORY_CUT, UNIT_CHANGE, DISAGREE, BASES)
_LINE = next(x for x in LINES if x.symbol == "VUAG")
_EQQQ = next(x for x in LINES if x.symbol == "EQQQ")


def _window(now: datetime) -> bool:
    asked = [now + timedelta(days=n) for n in range(7)]
    return all(
        w.weekday() == 0 and w.hour == 0 and asked_ - w >= history_write.ROLL_REACH
        for asked_, w in ((a, history_write.recent(a)) for a in asked)
    )


def _unit() -> bool:
    on, price = date(2026, 11, 16), Decimal(100)
    days = venues.sessions(_LINE.venue, date(2026, 11, 2), on - timedelta(1))
    given = [
        Bar(d, c, c, c, c, 1)
        for d, c in zip(days, [price, price, price * 100, *[price] * (len(days) - 3)], strict=True)
    ]
    kept, faults, parked = store.judge(_LINE, given, on)
    gone = given[2].day not in {b.day for b in kept}
    return gone and parked is not None and store_parts.ASTRAY in parked.reason


def _rolled(life: _Life) -> bool:
    start, price = datetime(2026, 11, 2, 8, tzinfo=UTC), Decimal(100)
    keep = history_write.keeper(life.desk / "rolled-bars.db", {_LINE.symbol: 1})
    fives = tuple(Candle(start + timedelta(minutes=5 * n), price, price, price, price, 1, "ibkr")
                  for n in range(24))  # fmt: skip
    keep(_LINE, "5m", fives)
    keep(_LINE, "15m", (Candle(start, price, price + 1, price, price + 1, 9, "ibkr"),))
    path, end = life.desk / "rolled-bars.db", start + timedelta(days=1)
    history_write.roll(path, _LINE, end)
    told = history_write.clashes(path, _LINE, end)
    held = bars.timed(path, _LINE, "15m", start, end)[0]
    return held.close == price + 1 and told == [
        f"{_LINE.symbol} 15m 2026-11-02 08:00: rolled and held differ"
    ]


def _bases() -> bool:
    mon, fri = date(2026, 11, 16), date(2026, 11, 13)
    buy = Fill("e3", "o3", _EQQQ.symbol, 1, Decimal(310), mon)
    closes = {_LINE.symbol: Decimal(100), _EQQQ.symbol: Decimal(300)}
    last = {_LINE.symbol: Decimal(101), _EQQQ.symbol: Decimal(312)}
    cost = charges(_EQQQ, Leg.BUY, 1, buy.price, Decimal(1)).total
    own = 10 * (last[_LINE.symbol] - closes[_LINE.symbol]) + last[_EQQQ.symbol] - buy.price - cost
    now, mood = datetime(2026, 11, 16, 14, tzinfo=UTC), pnl.Mood.TRADING
    text = pnl.report(now, fri, LINES, {_LINE.symbol: 10}, [buy], closes, last, {}, Decimal(1000),
                      mood, own=own)  # fmt: skip
    rows = [x for x in text.splitlines() if " sh " in x]
    return len(rows) == 2 and all("since" in x for x in rows) and "since bought" in text


def _lives(
    words: str, holds: Callable[[_Life, date], bool]
) -> tuple[str, Callable[[_Life, date], None]]:
    def event(life: _Life, on: date) -> None:
        life.promise(words, holds(life, on))
        life.live(on)

    return words, event


DATA_EVENTS: tuple[tuple[str, Callable[[_Life, date], None]], ...] = (
    _lives(HISTORY_CUT, lambda _life, on: _window(datetime.combine(on, datetime.min.time(), UTC))),
    _lives(UNIT_CHANGE, lambda _life, _on: _unit()),
    _lives(DISAGREE, lambda life, _on: _rolled(life)),
    _lives(BASES, lambda _life, _on: _bases()),
)


NEVER = "a venue the keeper never refreshed is refused by the price store's door, naming its line"


def never_refreshed(life: _Life, on: date) -> None:
    """24 November, desk-day: Stale, AAPL: no US bars held, never refreshed. Every venue but one
    was refreshed to the day; the one has no record at all. The door must refuse, naming it."""
    lines = sorted(life.market, key=lambda x: x.symbol)
    stored, bare = life.desk / "keeper-never", lines[0].venue
    for venue in {x.venue for x in lines} - {bare}:
        fresh = Kept(on - timedelta(days=1), datetime.combine(on, time(), UTC), 1, {}, frozenset())
        record(stored / keeper.DAILY / venue, fresh)
    try:
        keeper.saved(stored, on, lines)
    except keeper.Stale as refusal:  #: the keeper's own word that the venue was never refreshed
        life.promise(NEVER, lines[0].symbol in str(refusal) and "never refreshed" in str(refusal))
    else:
        life.promise(NEVER, False)
    life.live(on)


SHUT_WAIT = (
    "a rehearsal's shut market gives each order seconds, so a Friday's orders end inside its limit"
)
FRIDAYS = 313  #: the orders of a whole Friday's rehearsal (28 November's measure)


def shut_wait(life: _Life, on: date) -> None:
    """22 November, the rehearsal: zoo orders waited 120 s each in a shut market, would have
    reached the runner's 3600 s and posted a false NO-GO. The door of the rehearsal's account
    must give an order seconds, so a Friday's orders wait inside the rehearsal's own limit."""
    door = placing.Shut(paper.DESK)
    each = placing._wait(door) + 6  # noqa: SLF001  #: the door's one wait, and 6 s more an order
    life.promise(SHUT_WAIT, FRIDAYS * each + 3 * 30 < command.RUN_SECONDS)  #: three 30 s dials
    life.live(on)


SLOW_STEP = "a rehearsal step whose gateway read times out is named, and the next step still runs"


def _quiet(on: date) -> datetime:
    """The day's first moment, on the desk's one calendar, with no market near it nor five
    minutes after: midnight UTC is 19:00 in New York in winter, inside its extended hours."""
    every = timedelta(minutes=5)
    moments = (datetime.combine(on, time(), UTC) + n * every for n in range(24 * 12))
    for at in moments:
        if not trading(at) and not trading(at + every):
            return at
    raise LookupError(f"{on}: every five minutes of the day has a market near")


def slow_step(life: _Life, on: date) -> None:
    """22 November, the rehearsal: a step's account read waited 30 s and timed out (TimeoutError).
    The rehearsal must name that step as failed, never end, and run the step after it."""
    stepped = list[datetime]()

    def step(_desk: object, at: datetime) -> None:
        stepped.append(at)
        if len(stepped) == 1:
            raise TimeoutError("timed out")

    first = _quiet(on)
    real = vars(running)["step"]
    vars(running)["step"] = step  # the first step's read times out
    try:
        failed, stopped, unrun = command._live(  # noqa: SLF001  #: the rehearsal's own loop of steps
            None,  # type: ignore[arg-type]  # the stub step reads no desk
            [first, first + timedelta(minutes=5)],
            lambda: first,
        )
    except TimeoutError:  #: the step's timeout ended the rehearsal: the promise fails
        failed, stopped, unrun = [], "ended", 1
    finally:
        vars(running)["step"] = real
    named = len(failed) == 1 and "TimeoutError" in failed[0]
    life.promise(SLOW_STEP, named and len(stepped) == 2 and not stopped and not unrun)
    life.live(on)


ONE_READ = "the pound's rates, asked for a thousand times with the file unchanged, are read once"
ASKS = 1000  #: more than a deep world's days and trips: each asked the rates file afresh


def one_read(life: _Life, on: date) -> None:
    """22 November, deep SimCity: no end in 7200 s, in the currency gain's loop over the trips,
    each reading the rates file whole. The file unchanged, any number of asks must read it once."""
    foreign = next(x for x in LINES if x.currency != "GBP")
    home, parsed = life.desk / "one-read", list[Path]()
    home.mkdir(exist_ok=True)
    real, name = vars(book_parts)["_BY_CURRENCY"], vars(book_parts)["RATES"]

    def counted(path: Path) -> object:
        parsed.append(path)
        return real(path)

    vars(book_parts)["RATES"] = "one-read-rates.csv"  # the world's own rates file is left alone
    vars(book_parts)["_BY_CURRENCY"] = counted  # each reading of the file is counted
    try:
        book.record_rates(home, on, {foreign.currency: Decimal(1)})
        for _ in range(ASKS):
            book.rate(home, foreign.currency, on)
    finally:
        vars(book_parts)["_BY_CURRENCY"], vars(book_parts)["RATES"] = real, name
    life.promise(ONE_READ, len(parsed) <= 1)
    life.live(on)


AUDIT_WAIT = "a reader behind a held write is refused by name after its limit, never a bare lock"


def audit_waits(life: _Life, on: date) -> None:
    """27 November, the store audit: its reader waited 5 s on a store another process held
    ("database is locked"). The reader must end inside its limit in the named StoreWait, saying
    its pid and the database, never in SQLite's bare word."""
    hot = life.desk / "audit-bars.db"
    with bars.writing(hot) as round_:
        round_.daily(YARDSTICK, [Bar(on, *(Decimal(1),) * 4, 1)])
    with closing(sqlite3.connect(hot.with_name(bars.HISTORY))) as old:
        old.execute("DROP TABLE withdrawn")  #: the reader must now write the table: it waits
    named, wait = False, bars.WAIT
    bars.WAIT = 0.05  #: the world will not wait the five seconds a real night does
    try:
        with closing(sqlite3.connect(hot.with_name(bars.HISTORY), isolation_level=None)) as other:
            other.execute("BEGIN IMMEDIATE")
            try:
                bars.daily(hot, YARDSTICK)
            except bars.StoreWait as busy:  #: the store's own word, its waiter and its database
                named = f"pid {os.getpid()}" in str(busy) and bars.HISTORY in str(busy)
    finally:
        bars.WAIT = wait
    life.promise(AUDIT_WAIT, named)
    life.live(on)


ID_FREED = "a conversation ends when the gateway has closed its side: the next finds the id free"


class _Gateway:
    """A gateway that holds a client id until the desk has shut its side and read to the end:
    one link, as the socket and its file, for each conversation."""

    taken = False

    def __enter__(self) -> _Gateway:
        if _Gateway.taken:
            raise ConnectionError(
                "the gateway says 326: Unable to connect as the client id is in use"
            )
        _Gateway.taken = True
        self.shut = False
        return self

    def __exit__(self, *_gone: object) -> None:
        return None

    def makefile(self, _mode: str) -> AbstractContextManager[None]:
        return nullcontext()

    def sendall(self, _data: bytes) -> None:
        return None

    def settimeout(self, _seconds: float) -> None:
        return None

    def shutdown(self, _how: int) -> None:
        self.shut = True

    def recv(self, _size: int) -> bytes:
        if not self.shut:
            raise TimeoutError("timed out")  #: the gateway waits for the desk to hang up
        _Gateway.taken = False  #: its side is closed: the id is free
        return b""


def client_id_kept(life: _Life, on: date) -> None:
    """1 December, desk-day: the gateway said 326, the client id already in use, at an order. Two
    conversations back to back under the desk's one client id must both be answered."""
    _Gateway.taken = False
    real = vars(paper)["socket"]
    vars(paper)["socket"] = SimpleNamespace(
        create_connection=lambda *_a, **_k: _Gateway(), SHUT_WR=socket.SHUT_WR
    )  # the paper port is a gateway of this world's
    try:
        answered = [paper.dial(lambda _wire, _send: "answered") for _ in range(2)]
    except ConnectionError:  #: the refusal of 1 December: the promise fails, the night goes on
        answered = []
    finally:
        vars(paper)["socket"] = real
    life.promise(ID_FREED, answered == ["answered"] * 2)
    life.live(on)


GAPPED_LINE = (
    "a line trading under the stop of its last close is left out of a conformance run's plan"
)


def gapped_line(life: _Life, on: date) -> bool:
    """3 December, conformance-london: IB1T traded at 4.06 under the 4.11 stop sized from its close,
    and its buys were refused by the emergency rule. Of two lines the dearer traded opens 15% under
    its close; the plan must draw the other, whose buy then stands over its stop. False on a day
    London is shut: still owed."""
    if venues.sessions(YARDSTICK.venue, on, on) != (on,):
        life.live(on)  #: London is shut: no run is planned, still owed
        return False
    both = [x for x in LINES if x.retail and x.leverage == 1 and x.venue == YARDSTICK.venue][:2]
    before = venues.sessions(YARDSTICK.venue, on - 9 * timedelta(days=1), on)[-2]
    home = life.desk / f"gapped-{on}"
    with bars.writing(home / keeper.HOT) as round_:
        for line, gap, volume in zip(both, (Decimal("0.85"), Decimal(1)), (9, 1), strict=True):
            one = Decimal(10)
            round_.daily(line, [Bar(before, one, one, one, one, volume * 1000)])
            now = venues.hours(line.venue, on).open
            round_.five(line, [Five(now, *(one * gap,) * 4, 1)])
    record(
        home / keeper.DAILY / YARDSTICK.venue,
        Kept(on, datetime.combine(on, time(), UTC), 1, {}, frozenset()),
    )
    fx = {both[0].currency: Decimal(1), both[1].currency: Decimal(1)}
    refused = next(x for x in LINES if x.retail is False)
    run = conformance_parts.plan(both, refused, on, fx, "0000", home)
    life.promise(GAPPED_LINE, run.first.line == both[1] and run.first.stop < both[1].leverage * 10)
    life.live(on)
    return True


NO_LINE = "a market the broker lists no plain line of ends its run in a named row of the ledger"


def no_plain_line(life: _Life, on: date) -> None:
    """1 December, conformance-us died on ValueError: the broker lists no plain line of the market
    for the run to trade. The run is no clean one and no silence: the soak's ledger keeps the row
    naming the error as its newest fault, the error stands, and nothing is sent."""
    root, sent = life.desk / "no-plain-line", len(life.pretend.submitted())
    now, refused = datetime.combine(on, time(), UTC), next(x for x in LINES if x.retail is False)

    def trade(_root: Path, _market: str, _clock: Callable[[], datetime]) -> tuple[bool, str]:
        conformance_parts.plan([], refused, on, {}, "0000", root)
        return True, "unreachable"

    try:
        conformance_tape.soak(root, "us", lambda: now, trade)
        raised = False
    except ValueError:  #: the run's own refusal: the row is judged, not the raise
        raised = True
    fault = conformance_tape.streaks(root)["us"].fault
    kept = fault is not None and "ValueError: the broker lists no plain line" in fault[1]
    life.promise(NO_LINE, raised and kept and len(life.pretend.submitted()) == sent)
    life.live(on)


REFUSED_CANCEL = (
    "a cancel the broker refuses on an order it still lists working ends the kill switch naming it,"
    " the other side's cancels sent, nothing new ordered"
)


def refused_cancel(life: _Life, on: date) -> None:
    """5 December, rehearsal: the broker answered 10148 to the cancel of a zoo order it still listed
    working. The kill switch's cancel must end in NotCancelled naming that order, after the desk's
    own side was sent its cancels too; no order is sent."""
    sent, line = len(life.pretend.submitted()), _EQQQ
    listed = {line.symbol: Listing(line, "1", "SMART", 1, ((Decimal(0), Decimal("0.01")),))}
    stuck = "20261204-zoo_vwap_reversion_5m-MSTR-1555B"

    def resting(client: int, number: str, ref: str) -> Resting:
        return Resting(
            "b" + number, number, str(client), "DU1", line.symbol, "BUY",
            Decimal(1), "MKT", "1", ref, "Submitted", Decimal(1), None,
        )  # fmt: skip

    book_ = (resting(paper.DESK, "7", "mine"), resting(paper.ZOO_CLIENT, "9", stuck))
    asked: list[int] = []

    def cancel(
        _wire: object, _send: object, numbers: Sequence[str], door: paper.Door
    ) -> dict[str, str]:
        asked.append(door.client)
        return {
            n: "10148: OrderId that needs to be cancelled cannot be cancelled, state:"
            for n in numbers
            if door.client == paper.ZOO_CLIENT
        } | {n: "Cancelled" for n in numbers if door.client == paper.DESK}

    real = vars(paper)["read"], vars(paper)["dial"], vars(placing_parts)["cancel"]
    vars(paper)["read"] = lambda _door: paper.Account((), book_)
    vars(paper)["dial"] = lambda talk, *_a: talk(None, None)
    vars(placing_parts)["cancel"] = cancel
    try:
        placing.Paper(listed, life.desk, lambda: datetime.now(UTC), paper.Door(paper.DESK)).cancel()
        named = False
    except placing.NotCancelled as err:  #: the refusal of 5 December, named with its order
        named = stuck in str(err) and "10148" in str(err)
    finally:
        vars(paper)["read"], vars(paper)["dial"], vars(placing_parts)["cancel"] = real
    life.promise(
        REFUSED_CANCEL,
        named
        and sorted(asked) == [paper.DESK, paper.ZOO_CLIENT]
        and len(life.pretend.submitted()) == sent,
    )
    life.live(on)


SIZED_STOP = (
    "the desk's own buy waiting for the open, its stop sized for the book and that buy,"
    " is the desk's book at the preflight"
)
_VHYG = next(x for x in LINES if x.symbol == "VHYG")


def sized_stop(life: _Life, on: date) -> None:
    """7 December, preflight 07:15: NOT READY on ValueError 'it is not the desk's book: VHYG: the
    desk's own stop resting at the broker is for 25, the desk's book 24', its market buy of 1
    waiting for the open. The order and its stop agree: the day's check must name nothing."""
    root, line = life.desk / f"sized-stop-{on}", _VHYG
    root.mkdir(parents=True, exist_ok=True)
    listed = {line.symbol: Listing(line, "1", "LSEETF", 1, ((Decimal(0), Decimal("0.01")),))}

    def resting(number: str, action: str, shares: int, kind: str) -> Resting:
        return Resting(
            "b" + number, number, str(paper.DESK), "DU1", line.symbol, action, Decimal(shares),
            kind, "1", f"20261207-{number}", "PreSubmitted", Decimal(shares), None,
        )  # fmt: skip

    holding = paper.Holding("DU1", line.symbol, "STK", line.currency, Decimal(24))
    orders = (resting("7", "SELL", 25, "STP"), resting("8", "BUY", 1, "MKT"))  #: its stop, its buy
    account = paper.Account((holding,), orders)
    real = vars(listing)["read"], vars(paper)["read"], vars(book)["positions"]
    vars(listing)["read"] = lambda *_a: listed  # the broker lists the line
    vars(paper)["read"] = lambda _door: account  # the account of that morning
    vars(book)["positions"] = lambda path, *_a, **_k: {line.symbol: 24} if path == root else {}
    try:
        found = clearance.check(
            root, datetime.combine(on, time(7, 15), UTC), paper.Door(paper.DESK)
        )
    finally:
        vars(listing)["read"], vars(paper)["read"], vars(book)["positions"] = real
    life.promise(SIZED_STOP, found.found == ())  #: the preflight's check names nothing
    life.live(on)


ROUND_LOCK = "a keeper round beside a held lock on the long database ends, its bars kept"


def round_beside_lock(life: _Life, on: date) -> None:
    """1 December, job:keeper: OperationalError 'database is locked'. Its round copied the week
    into the long database while another writer held that one, and the job died. A round never
    rolls (O349): beside the held lock it must end, no line missed, its five-minute bar kept."""
    hot = life.desk / f"round-lock-{on}" / keeper.HOT
    first = venues.sessions(YARDSTICK.venue, on, on + timedelta(days=10))[0]  #: asks in session
    now = venues.hours(YARDSTICK.venue, first).open + timedelta(hours=1)
    bar = Five(now - timedelta(minutes=5), *(Decimal(1),) * 4, 1)
    with bars.writing(hot) as made:  # both databases made
        made.five(YARDSTICK, ())
    wait, bars.WAIT = bars.WAIT, 0.05  #: the world will not wait the five seconds a real night does
    try:
        with closing(sqlite3.connect(bars.files(hot)[bars.DAILY], timeout=0)) as other:
            other.execute("BEGIN IMMEDIATE")  #: the other writer's write, in flight all round
            _, missed = keeper.keep(
                hot.parent, now, [YARDSTICK], five=lambda _line, _at: (bar,),
                clock=lambda: 0.0, series=(), back=lambda _line, _at: (), every=(),
            )  # fmt: skip
    finally:
        bars.WAIT = wait
    life.promise(ROUND_LOCK, not missed and bool(bars.five(hot, YARDSTICK, bar.start, now)))
    life.live(on)


LIVE_WAIT = "a keeper round behind a held write to the live database is refused by name, never bare"


def keeper_live_wait(life: _Life, on: date) -> None:
    """14 December, job:keeper-live: StoreWait, pid (keeper.py) waited 5.0 seconds for
    market_live.db, held by another. A round whose reader must write a missing table, behind a
    held write, ends inside its limit in the named StoreWait: its pid and the live database."""
    hot = life.desk / f"live-wait-{on}" / keeper.HOT
    first = venues.sessions(YARDSTICK.venue, on, on + timedelta(days=10))[0]
    now = venues.hours(YARDSTICK.venue, first).open + timedelta(hours=1)
    bar = Five(now - timedelta(minutes=5), *(Decimal(1),) * 4, 1)
    with bars.writing(hot) as made:
        made.five(YARDSTICK, ())
    with closing(sqlite3.connect(hot)) as old:
        old.execute("DROP TABLE withdrawn")  #: the round's reader must now write the table
    named, wait = False, bars.WAIT
    bars.WAIT = 0.05  #: the world will not wait the five seconds a real night does
    try:
        with closing(sqlite3.connect(hot, timeout=0)) as other:
            other.execute("BEGIN IMMEDIATE")
            try:
                keeper.keep(
                    hot.parent, now, [YARDSTICK], five=lambda _line, _at: (bar,),
                    clock=lambda: 0.0, series=(), back=lambda _line, _at: (), every=(),
                )  # fmt: skip
            except bars.StoreWait as busy:
                named = f"pid {os.getpid()}" in str(busy) and keeper.HOT in str(busy)
    finally:
        bars.WAIT = wait
    life.promise(LIVE_WAIT, named)
    life.live(on)


ROLL_WAIT = (
    "the nightly roll behind a held write to the long database is refused by name, never bare"
)


def keeper_roll_wait(life: _Life, on: date) -> None:
    """15 December, job:keeper-roll: StoreWait, pid (keeper.py) waited 5.0 seconds for
    market_history.db, held by another. The roll, opening the long database behind a held write,
    ends inside its limit in the named StoreWait: its pid and the long database."""
    hot = life.desk / f"roll-wait-{on}" / keeper.HOT
    with bars.writing(hot) as made:  # both databases made
        made.five(YARDSTICK, ())
    long = bars.files(hot)[bars.DAILY]
    with closing(sqlite3.connect(long)) as old:
        old.execute("DROP TABLE withdrawn")  #: the roll's opener must now write the table
    named, wait = False, bars.WAIT
    bars.WAIT = 0.05  #: the world will not wait the five seconds a real night does
    try:
        with closing(sqlite3.connect(long, timeout=0)) as other:
            other.execute("BEGIN IMMEDIATE")
            try:
                keeper_live.roll(hot)
            except bars.StoreWait as busy:
                named = f"pid {os.getpid()}" in str(busy) and long.name in str(busy)
    finally:
        bars.WAIT = wait
    life.promise(ROLL_WAIT, named)
    life.live(on)


DIED_NIGHT = "a deep run dead of a file error is told as no verdict, never a NO-GO on its own"


def died_night(life: _Life, on: date) -> None:
    """14 December, preflight: NO-GO on ValueError 'RED: SIMCITY DIED, 2026-12-13 23:00 UTC:
    PermissionError: [WinError 5] Access is denied'. A night dead of a file error judged nothing:
    the record read must say Stale (NOT READY), never the error that halts buying."""
    file, died = "deep.record", datetime.combine(on - timedelta(days=1), time(23), UTC)
    home = life.desk / f"died-night-{on}" / "desk"
    record_dir = home.parent / command.RECORD_HOMES[file]
    record_dir.mkdir(parents=True, exist_ok=True)
    words = "PermissionError: [WinError 5] Access is denied: 'data\\desk\\wor"
    green = f"SIMCITY GREEN, {died - timedelta(days=1):%Y-%m-%d %H:%M} UTC"
    rows = (green, f"RED: SIMCITY DIED, {died:%Y-%m-%d %H:%M} UTC: {words}")
    (record_dir / file).write_text("\n".join(rows) + "\n", encoding="utf-8")
    try:
        command._fresh(home, file, datetime.combine(on, time(7, 15), UTC))
        told = False
    except command.Stale:
        told = True
    except ValueError:  #: the NO-GO of that morning
        told = False
    life.promise(DIED_NIGHT, told)
    life.live(on)


NO_ANSWER = "a phone the network cuts off is a message that waits, named; the key is never shown"
_KEY = "123456:SECRETpart_of-the-key"
_RESET = ConnectionResetError(
    10054, "An existing connection was forcibly closed by the remote host"
)


def phone_cut_off(life: _Life, on: date) -> None:
    """22 December, desk-day, Undelivered: api.telegram.org's connection was forcibly closed
    (WinError 10054) as the day's messages went. His phone not taking one is a wait, noted by
    name, never an error: the step ends, the message stays asked and the key is never shown."""
    root, env = life.desk / f"cut-off-{on}", {"TELEGRAM_BOT_TOKEN": _KEY, "TELEGRAM_CHAT_ID": "7"}
    desk = running_notes.Desk(
        root, life.room, messenger.telegram(env), lambda _on: life.rates,
        root / "hot.db", lambda _on: ({}, set()), paper.Door(paper.DESK),
    )  # fmt: skip
    sent = len(life.pretend.submitted())
    at = datetime.combine(on, time(6), UTC)
    try:
        with patch.object(messenger, "urlopen", side_effect=URLError(_RESET)):
            running._say(desk, at, running.UNASKED)
    except messenger.Undelivered:  #: the fault the desk must not raise at a phone's cut line
        kept = False
    else:
        asked = messenger.waiting(root)
        words = " ".join(n.words for n in running_notes.notes(root))
        kept = bool(asked) and "10054" in words and _KEY.partition(":")[2] not in words
    life.promise(NO_ANSWER, kept and len(life.pretend.submitted()) == sent)
    life.live(on)


PART_FILLED = "a buy the broker fills only in part is lived and put right the morning after"
STRANDED = "a buy the desk dies on, left working at the broker, is put right the morning after"


def _lived_with(life: _Life, on: date, fault: Fault, words: str) -> bool | None:
    """21 December, job:deep: the book not the broker's on PARTIAL and STRAND days. The fault waits
    on every begun line's first order, so no day of two buys is waited for; False when no order met
    it (still owed). Lived, the morning after's repair must put it right, as the desk's own does."""
    broker, met, quiet = life.pretend, life.pretend.met[fault], life.pretend.quiet
    broker.quiet = True  #: only the planted fault, no random one beside it
    broker._faults.update(dict.fromkeys((x.symbol for x in life.begun(on)), fault))  # noqa: SLF001
    try:
        life.live(on)
    finally:
        broker.quiet = quiet
        broker._faults.clear()  # noqa: SLF001 - what no order met is not left waiting
    if broker.met[fault] == met:
        return False
    scenario = life.census.scenario
    said = put_right(life, on + timedelta(days=1))
    life.census.now(scenario)
    life.promise(words, not any(UNRESTED in w or w.startswith(NOT_DONE) for w in said))
    return None


def part_filled(life: _Life, on: date) -> bool | None:
    """A buy the broker fills only in part, lived and put right the morning after."""
    return _lived_with(life, on, Fault.PARTIAL, PART_FILLED)


def stranded(life: _Life, on: date) -> bool | None:
    """A buy the desk dies on, left working at the broker, lived and put right next morning."""
    return _lived_with(life, on, Fault.STRAND, STRANDED)
