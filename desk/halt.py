"""halt - WHAT STOPS THE DESK BUYING. A HALT (FIL-08, NS-06) is a typed record: called at a moment
for a reason, by someone, and in force until it is lifted. Nothing lifts one because time has
passed: the operator lifts any, and the part that called one lifts its own unless it is his alone.
While one is in force the send path refuses every buy, and the rules and the stops sell as ever; a
day's record names it, and its day is lost, only if it stood while a market of the desk's was open
(costing); the desk says it daily, counting days. THE BLOCKERS (FIL-04, TRD-01) are everything that
can stand between a rule's signal and its whole trade, each named once here; every morning's orders
leave one list of every blocker with the signals it blocked. Sending what is said to him is the
messenger's. A HALT CALLED THROUGH `stop` also has the broker cancel every buy of the desk's still
working (the stops resting stay); `call` alone cancels nothing. Its moments are its caller's word,
so the day's verdict also reads what the send path did (stopped). One process at a time writes or
reads these. HIS COMMAND (HALT_USAGE) calls a halt of his own, or lifts every halt in force."""

from __future__ import annotations

import csv
import io
import sqlite3
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from enum import Enum
from pathlib import Path
from uuid import uuid4

from desk import venues
from desk.broker import Broker
from desk.lines import Line
from desk.orders import Refused, Settings
from desk.risk import Standing, loss_limit

HALTS, BLOCKED = "halts.csv", "blocked"  #: the one record of halts; a folder, a list a morning
WOULD = "would_have_halted.csv"  #: beside it, what a halt would have been on paper: no halt
COLUMNS = ("called", "why", "by", "may_lift", "lifted", "lifted_why", "lifted_by")
OPERATOR = "the operator"  #: who calls a halt by hand, and may lift any
GAP_CALLER = "gap"  #: who calls the halt for a stop's sale that gapped past the loss limit
ALONE, EITHER = "the operator alone", "whoever called it, or the operator"  #: who may lift one
LISTED = ("order_id", "blocker", "filled", "reason")
#: the blocker column of a row that says an order was answered whole
ANSWERED_WHOLE = "ANSWERED_WHOLE"
HALT_USAGE = 'usage: python -m desk.halt <records folder> call|lift "<why, in his words>"'


class Blocker(Enum):
    """EVERY BLOCKER. A signal that did not become its whole trade is listed under the first
    of these it met, and its answer names which; so is a line no rule could decide."""

    UNREAD = "The line has no bar for the session before"
    KILL = "The kill switch is on"
    HALT = "A halt is in force"
    BOOK = "The book is not the broker's"
    HELD = "The line is held already, or was sold this morning"
    GATE = "The pre-trade gate refused it"
    BROKER = "The broker, or the desk's door to it, did not take it whole"
    CARRIED = "Not sent yet, owed once more: the step's time was spent, or no live price"


class Stopped(Refused):
    """An order the send path refused before it went, and the blocker that stood in its way."""

    def __init__(self, blocker: Blocker, words: str) -> None:
        super().__init__(words)
        self.blocker = blocker


@dataclass(frozen=True)
class Halt:
    """One halt. Its moments are in UTC and each has its reason, and somebody called it, or
    it cannot be made."""

    at: datetime  #: when it was called
    why: str  #: with the moment and the caller, what the halt is known by
    #: when, why and by whom it was lifted; None while it is in force
    lifted: tuple[datetime, str, str] | None = None
    by: str = OPERATOR  #: who called it
    his: bool = True  #: only the operator lifts it; if not, whoever called it may too

    def __post_init__(self) -> None:
        who = (self.by, *(self.lifted[2:] if self.lifted else ()))
        for moment, why in ((self.at, self.why), *((self.lifted[:2],) if self.lifted else ())):
            unsaid = not why.strip() or not all(name.strip() for name in who)
            if moment.utcoffset() != timedelta(0) or unsaid or moment < self.at:
                raise ValueError(
                    f"a halt called at {self.at} by {self.by!r} for {self.why!r}, lifted "
                    f"{self.lifted}: each needs a time in UTC, a reason and who did it, "
                    "and it is lifted no sooner than called"
                )

    @property
    def since(self) -> str:
        who = "" if self.by == OPERATOR else f" by {self.by}"
        return f"called {self.at:%Y-%m-%d %H:%M} UTC{who}: {self.why}"

    def on(self, day: date) -> bool:
        """In force at some moment of the day, by UTC's date: the day it was called on, the
        day it was lifted on, whatever the hour, and every day between."""
        return self.at.date() <= day and (self.lifted is None or day <= self.lifted[0].date())

    def during(self, start: datetime, end: datetime) -> bool:
        """In force at some moment from start to end, both included."""
        return self.at <= end and (self.lifted is None or start <= self.lifted[0])

    def words(self, day: date) -> str:
        """What the desk says of it on a day it was in force: on its last, that it is lifted."""
        if self.lifted is not None and self.lifted[0].date() <= day:
            at, why, _ = self.lifted
            return f"HALT LIFTED at {at:%Y-%m-%d %H:%M} UTC ({why}); it was {self.since}."
        return (
            f"HALT IN FORCE, day {(day - self.at.date()).days + 1}, {self.since}. The desk buys "
            "nothing until it is lifted; the rules and the stops sell as ever."
        )


@dataclass(frozen=True)
class Blocked:
    """A signal that did not become its whole trade one morning, or a line not read."""

    order_id: str  #: the signal, by the order it asked for; of a line not read, its symbol
    blocker: Blocker
    filled: int  #: the shares that did trade: all but a part fill has none
    reason: str  #: the refusal, or the broker's answer, in its own words


def call(root: Path, at: datetime, why: str, by: str = OPERATOR, his: bool = True) -> Halt:
    """A HALT IS CALLED: from now the send path sends no buy. Whoever calls it gives the
    moment and the reason, and says who they are and whether it is the operator's alone to
    lift: called by hand it is his own. No well-made halt is refused for what the record
    holds; one already in force from that caller for that moment and reason is the same
    halt, and is not kept twice."""
    record, halt = kept(root), Halt(at, why, None, by, his)
    if halt not in record:
        _keep(root / HALTS, COLUMNS, map(_row, (*record, halt)))
    return halt


@dataclass(frozen=True)
class Halted:
    """What a halt did when it was called: the halt, and the working buys the broker cancelled."""

    halt: Halt
    cancelled: tuple[str, ...]  #: the desk's order ids the broker cancelled

    def words(self) -> str:
        """In plain English: the halt, and what the broker cancelled."""
        names = f": {', '.join(self.cancelled)}" if self.cancelled else ""
        return (
            f"{self.halt.words(self.halt.at.date())} The broker cancelled "
            f"{len(self.cancelled)} buy still working{names}; the stops resting stay."
        )


def stop(
    root: Path, broker: Broker, at: datetime, why: str, by: str = OPERATOR, his: bool = True
) -> Halted:
    """A HALT THAT CANCELS: the halt is on the record first, so no buy is sent even if the
    broker cannot be reached; then the broker cancels every order of the desk's still working
    (a working order is a buy; the stops resting stay). Called again, it cancels again."""
    called = call(root, at, why, by, his)
    return Halted(called, tuple(broker.cancel()))


def lift(root: Path, halt: Halt, at: datetime, why: str, by: str = OPERATOR) -> Halt:
    """A HALT IS LIFTED: that one, as it stands in force (in_force), and no other; by whoever
    may, the operator, or the part that called it once what it was called for has ended,
    unless it is his alone, with the reason. One that is not in force is an error."""
    if by != OPERATOR and (halt.his or by != halt.by):
        raise ValueError(f"{by!r} may not lift the halt {halt.since}: {OPERATOR} may")
    return _lifted(root, {halt: replace(halt, lifted=(at, why, by))})[0]


def _lifted(root: Path, lifts: dict[Halt, Halt]) -> tuple[Halt, ...]:
    """Each halt lifted as it stands in force, all in one write, or none: one not in force is
    an error, and nothing is written."""
    record = kept(root)
    for halt in lifts:
        if halt.lifted is not None or halt not in record:
            raise ValueError(f"no halt {halt.since} is in force: none of {len(lifts)} lifted")
    if lifts:
        _keep(root / HALTS, COLUMNS, (_row(lifts.get(halt, halt)) for halt in record))
    return tuple(lifts.values())


def kept(root: Path) -> tuple[Halt, ...]:
    """Every halt ever called, oldest first, lifted or not. No record is a desk never halted;
    one that is there and is not exactly as the desk writes it is an error, never no halt."""
    path = root / HALTS
    return tuple(_halt(path, row) for row in _rows(path, COLUMNS)) if path.exists() else ()


def _halt(path: Path, row: list[str]) -> Halt:
    try:
        called, why, by, may_lift, at, lifted_why, lifted_by = row
        lifted = (datetime.fromisoformat(at), lifted_why, lifted_by) if at else None
        halt = Halt(datetime.fromisoformat(called), why, lifted, by, may_lift == ALONE)
    except ValueError as fault:
        raise ValueError(f"{path}: {row} is no halt of the desk's: {fault}") from fault
    if _row(halt) != tuple(row):
        raise ValueError(f"{path}: {row} is no halt as the desk writes one, so nothing is bought")
    return halt


def _row(halt: Halt) -> tuple[str, ...]:
    at, why, who = halt.lifted or (None, "", "")
    may_lift = ALONE if halt.his else EITHER
    lifted = (at.isoformat() if at else "", why, who)
    return (halt.at.isoformat(), halt.why, halt.by, may_lift, *lifted)


def in_force(root: Path) -> tuple[Halt, ...]:
    """The halts in force now, called and not lifted: the send path asks before every buy."""
    return tuple(halt for halt in kept(root) if halt.lifted is None)


def gap_why(order_id: str, price: object) -> str:
    """The reason of a gap halt: the stop's sale order id, then its words (one home)."""
    return f"{order_id}: the stop sold at {price}, a gap past the loss limit"


def gaps_on(root: Path, order_id: str) -> bool:
    """A gap halt called for this sale order, by its caller and its id, never its words."""
    return any(h.by == GAP_CALLER and h.why.partition(":")[0] == order_id for h in kept(root))


def on(root: Path, day: date) -> tuple[Halt, ...]:
    """The halts in force at some moment of a day (Halt.on): the day's record names them."""
    return tuple(halt for halt in kept(root) if halt.on(day))


def costing(root: Path, day: date, lines: Iterable[Line]) -> tuple[Halt, ...]:
    """THE HALTS A DAY'S RECORD NAMES (M9, his 22 Dec): in force from the open to the closing
    auction of a market it trades that day; on a day with no hours known, every one on it (on)."""
    known = day.year in venues.HOURS_YEARS
    trading = {x.venue for x in lines if known and venues.sessions(x.venue, day, day) == (day,)}
    spans = [(s.open, s.auction) for s in (venues.hours(m, day) for m in sorted(trading))]
    return tuple(h for h in on(root, day) if not spans or any(h.during(*s) for s in spans))


def said(root: Path, day: date) -> str | None:
    """WHAT THE DESK SAYS EVERY DAY a halt is in force, in plain English, each halt with its
    reason and the days it has run; None on a day with none."""
    return " ".join(halt.words(day) for halt in on(root, day)) or None


def note(root: Path, day: date, blocked: Iterable[Blocked], whole: Iterable[str] = ()) -> None:
    """ADD A MORNING'S ANSWERS TO ITS LIST, each as a row added to the end of the day's file, never
    the file swapped whole. The list in force is read from the rows: an order's last row is its
    answer, and one answered whole (by its order's id) leaves it. What was answered before and is
    not answered now stays. So a morning run again, or one that died, loses nothing. The list is
    there from the first call, for a morning on which none is blocked."""
    path = root / BLOCKED / f"{day}.csv"
    rows = [*((i, ANSWERED_WHOLE, 0, "") for i in whole), *(_row_of(b) for b in blocked)]
    path.parent.mkdir(parents=True, exist_ok=True)
    with _locked(path, write=True):
        if path.exists():
            _listed_rows(path, _read(path, LISTED))  #: a list that is not the desk's takes no row
        with path.open("a", newline="", encoding="utf-8") as out:
            writer = csv.writer(out)
            if out.tell() == 0:
                writer.writerow(LISTED)
            writer.writerows(rows)


def _row_of(b: Blocked) -> tuple[str, str, int, str]:
    """A blocked order as the row that answers for it."""
    return b.order_id, b.blocker.name, b.filled, b.reason


def _listed_rows(path: Path, rows: list[list[str]]) -> list[Blocked]:
    """The list in force from a day's rows: each order stands as its last row, in the order of
    those last rows; a row for an order answered whole removes it; a row cut short is named."""
    found: dict[str, Blocked] = {}
    for number, row in enumerate(rows, start=2):
        try:
            order, name, filled, why = row
            found.pop(order, None)
            if name != ANSWERED_WHOLE:
                found[order] = Blocked(order, Blocker[name], int(filled), why)
        except (KeyError, ValueError) as fault:
            raise ValueError(
                f"{path}: row {number} {row!r} is not a row of the desk's blockers: {fault!r}"
            ) from fault
    return list(found.values())


def _listed(path: Path) -> list[Blocked]:
    """A morning's list as it is kept; none kept yet is none listed, for whoever adds to it."""
    return _listed_rows(path, _rows(path, LISTED)) if path.exists() else []


def stopped(root: Path, day: date) -> int | None:
    """The signals a morning's list holds under the kill switch or a halt: what the send path
    did, whatever moments the halts were given. None for a day whose orders were never sent."""
    path, stops = root / BLOCKED / f"{day}.csv", (Blocker.KILL, Blocker.HALT)
    return sum(b.blocker in stops for b in _listed(path)) if path.exists() else None


def morning(root: Path, day: date) -> dict[Blocker, tuple[Blocked, ...]]:
    """THE MORNING'S ONE LIST: every blocker, each with the signals it blocked that morning,
    none left off for having blocked nothing. A day whose orders were never sent has no list,
    which is an error, never a morning on which nothing was blocked."""
    path = root / BLOCKED / f"{day}.csv"
    if not path.exists():
        raise ValueError(f"{day}: no list of blockers, its orders were never sent")
    found = _listed(path)
    return {blocker: tuple(b for b in found if b.blocker is blocker) for blocker in Blocker}


def listed(root: Path, day: date) -> str:
    """The morning's list in plain English, for whoever must be told."""
    found = morning(root, day)
    signals = sum(len(found[b]) for b in Blocker if b is not Blocker.UNREAD)
    said = (f"{b.value}: {', '.join(s.order_id for s in found[b]) or 'none'}." for b in Blocker)
    return f"BLOCKERS, {day}: {signals} signals blocked. {' '.join(said)}"


def drawdown(root: Path, at: datetime, standing: Standing, settings: Settings) -> str | None:
    """ON PAPER A DRAWDOWN PAST ITS LIMIT IS AN ALERT, NEVER A HALT (R-RUNNER-156): past a loss
    limit it records "would have halted" (once for a moment and reason, in WOULD, beside the
    record of halts, where it is in force nowhere) and returns the words for the messenger to
    send to him. None while the book is under both limits."""
    reached = loss_limit(standing, settings.capital, settings.day_loss, settings.week_loss)
    if reached is None:
        return None
    why = f"would have halted at {reached}; paper, so the desk still trades"
    path, row = root / WOULD, (at.isoformat(), why)
    kept_rows = _rows(path, ("at", "why")) if path.exists() else []
    if list(row) not in kept_rows:
        _keep(path, ("at", "why"), [*map(tuple, kept_rows), row])
    return f"DRAWDOWN ALERT: {why}."


class Held(Exception):
    """The file's lock is held: a writer is refused while any reader or writer holds it."""


@contextmanager
def _locked(path: Path, write: bool) -> Iterator[None]:
    """The one lock beside a kept file: readers share it, a writer holds it alone. Held, it is
    refused at once naming the file; never waited for, never retried (failure pattern 19)."""
    held = Held(f"{path} is held by another reader or writer of it: try again when it is free")
    with closing(sqlite3.connect(f"{path}.lock", timeout=0, isolation_level=None)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE" if write else "BEGIN")
            if not write:
                lock.execute("SELECT count(*) FROM sqlite_master").fetchall()
        except sqlite3.OperationalError as refused:
            if refused.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            raise held from None
        yield


def _rows(path: Path, names: tuple[str, ...]) -> list[list[str]]:
    """A kept file's rows under its own names, or an error: never a file read as empty."""
    with _locked(path, write=False):
        return _read(path, names)


def _read(path: Path, names: tuple[str, ...]) -> list[list[str]]:
    """The same, the caller holding the file's lock."""
    with path.open(newline="", encoding="utf-8") as kept_file:
        text = kept_file.read()  # bounded: one day's halts or blocked orders
    if text and not text.endswith("\n"):
        raise ValueError(f"{path}: its last row {text.splitlines()[-1]!r} is cut short")
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if rows[:1] != [list(names)]:
        raise ValueError(f"{path}: not the desk's record of halts and blockers")
    return rows[1:]


def _keep(path: Path, names: tuple[str, ...], rows: Iterable[tuple[object, ...]]) -> None:
    """Written whole to a part file, then swapped in, so a crash leaves the old file whole. The
    swap is made holding the file's exclusive lock, so no reader has it open and none meets it
    half written; each write has its own part, never another writer's (failure pattern 19)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{uuid4().hex}.part")  #: one per writer, never shared
    with _locked(path, write=True):
        try:
            with part.open("w", newline="", encoding="utf-8") as out:
                csv.writer(out).writerows([names, *rows])
            part.replace(path)
        finally:
            part.unlink(missing_ok=True)


def main(argv: Sequence[str], clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> int:
    """HIS COMMAND (HALT_USAGE): `call` calls a halt that is his alone; `lift` lifts every halt
    in force, whoever called it, in his words. It prints each halt's words and every halt still in
    force. The records folder is named and holds the desk's, never made or guessed (pattern 27)."""
    match list(argv):
        case [folder, "call" | "lift" as verb, why] if why.strip() and _records(Path(folder)):
            root, at = Path(folder), clock()
            if verb == "call":
                return _told(root, at, (call(root, at, why),))
            mine = {h: replace(h, lifted=(max(at, h.at), why, OPERATOR)) for h in in_force(root)}
            return _told(root, at, _lifted(root, mine))
        case [_, "call" | "lift" as verb, why] if not why.strip():
            raise SystemExit(f"halt {verb}: no reason given. {HALT_USAGE}")
        case [folder, "call" | "lift", _]:
            raise SystemExit(f"halt: {folder} holds no records of the desk's. {HALT_USAGE}")
        case [_, verb, _]:
            raise SystemExit(f"halt: no verb {verb!r}, only call or lift. {HALT_USAGE}")
        case _:
            raise SystemExit(HALT_USAGE)


def _records(root: Path) -> bool:
    """The desk's records folder: its record of halts, or its mornings' lists, are there."""
    return (root / HALTS).is_file() or (root / BLOCKED).is_dir()


def _told(root: Path, at: datetime, done: tuple[Halt, ...]) -> int:
    """What his command did, in plain English, and every halt still in force there."""
    still, said = in_force(root), [h.words((h.lifted or (at,))[0].date()) for h in done]
    words = said or ["No halt was in force: none lifted."]
    now = f"Halts in force now in {root}: {len(still)}{''.join(f'; {h.since}' for h in still)}."
    sys.stdout.write("".join(f"{line}\n" for line in (*words, now)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
