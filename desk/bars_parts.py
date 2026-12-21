"""bars_parts - what lets a five-minute bar into the fast store, split from desk/bars.py: each
bar judged on its own against its venue's calendar, then the line's bars against one another
and the closes held (DAT-11). desk/bars.py imports `checked` and passes it on.

A WAIT FOR THE STORE'S LOCK IS NAMED (R-RUNNER-329). SQLite's busy timeout (bars.WAIT, 5
seconds, far below the 240 a job is given) ends a wait for a file another holds; what it raises
says only "database is locked". `named` tells that end as it was: who waited, for which
database, how long, and whose tag it finds beside it (`holding` leaves it). No retry: the one
wait ends in the one error."""

from __future__ import annotations

import os
import sqlite3
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import closing, contextmanager, suppress
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from statistics import median_low
from typing import Any, TypeVar

from desk import venues
from desk.bars_schema import SCHEMA
from desk.lines import Line
from desk.spans import Five, Timed
from desk.store import FAR, JUMP, STRETCH

B = TypeVar("B", bound=Five | Timed)  #: a bar of the five-minute kind or of any other span
with closing(sqlite3.connect(":memory:")) as _made:
    _made.execute(SCHEMA[0])
    #: the columns of `bar` a writer needs a store to hold, read from the one schema; `source`
    #: is the one an old store lacks and is brought up to date with (bars_schema.SOURCED)
    WRITTEN = tuple(c[1] for c in _made.execute("PRAGMA table_info(bar)") if c[1] != "source")


def drifted(one: sqlite3.Connection, file: Path, reader: bool) -> None:
    """A writer refuses a store whose bar table lacks a column the desk writes, naming the file
    and each column, before any round begins; a reader writes no column, so it is let read."""
    held = {column[1] for column in one.execute("PRAGMA table_info(bar)")}
    if not reader and (gone := [name for name in WRITTEN if name not in held]):
        raise ValueError(f"{file}: its bar table lacks {', '.join(gone)}; no round begins")


def _entered(line: Line, bar: B) -> B | str:
    """The bar as it enters the store, or why it cannot be true on its own: the daily store's
    checks, made at five minutes. A bar belongs to a session's continuous trading: one that
    starts before the open, or at the close or after it, is no bar of that session."""
    prices, at = (bar.open, bar.high, bar.low, bar.close), f"{bar.start:%Y-%m-%d %H:%M}"
    known = bar.start.year in venues.HOURS_YEARS
    session = venues.open_at(line.venue, bar.start) if known else None
    if bar.start.date() in line.suspended:
        return f"{at} has a bar, yet {line.symbol} records the day as suspended"
    if session is None or bar.start >= session.close:
        return f"{at} is outside the trading hours of the {line.venue} calendar"
    if not all(p.is_finite() and p > 0 for p in prices) or bar.volume < 0:
        return f"{at} has a price or volume that cannot be"
    ends = (bar.open, bar.close)
    reach = (bar.low * (1 - STRETCH), bar.high * (1 + STRETCH))
    if not bar.low <= bar.high or not reach[0] <= min(ends) <= max(ends) <= reach[1]:
        return f"{at} has an open or close outside its high and low"
    return replace(bar, high=max(bar.high, *ends), low=min(bar.low, *ends))


def _near(bar: Five | Timed, other: Five | Timed) -> bool:
    """The bar's whole range lies within a market's move of the other's close."""
    return other.close / JUMP <= bar.low and bar.high <= other.close * JUMP


def checked(
    line: Line, bars: Iterable[B], held: Sequence[Decimal] = ()
) -> tuple[list[B], list[str]]:
    """The bars of one line that can be true, oldest first, and every fault found on the way.
    A moment given twice differently keeps neither bar. A bar a hundredfold from the middle
    of the closes held, or with none held the middle close of all that was given, is in a
    wrong unit, and is not kept. Any other move further
    than the store believes a market makes may be real: its bar is kept, and the move is a
    fault. Five minutes in which nothing traded have no bar, and that is no fault."""
    faults: list[str] = []
    given: dict[datetime, set[B]] = {}
    for bar in bars:
        given.setdefault(bar.start, set()).add(bar)
    sound: list[B] = []
    for start, said in sorted(given.items()):
        entered = _entered(line, next(iter(said))) if len(said) == 1 else None
        if entered is not None and not isinstance(entered, str):
            sound.append(entered)
        else:
            faults.append(entered or f"{start:%Y-%m-%d %H:%M} given {len(said)} ways; none kept")
    if not sound:
        return [], faults
    middle = median_low(held or [bar.close for bar in sound])
    kept: list[B] = []
    for bar in sound:
        at = f"{bar.start:%Y-%m-%d %H:%M}"
        if any(p >= middle * FAR or p * FAR <= middle for p in (bar.high, bar.low)):
            faults.append(f"{at} is a hundredfold from the bars around it: a wrong unit")
            continue
        if kept and not (_near(bar, kept[-1]) and _near(kept[-1], bar)):
            faults.append(f"{at} moved from {kept[-1].close} to {bar.close}")
        kept.append(bar)
    return kept, faults


#: A held day a fresh bar changes is copied here, with who replaced it, before the bar takes it.
NOTE = (
    "INSERT INTO correction SELECT venue, symbol, span, at, open, high, low, close, volume,"
    " source, ? FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at = ?"
    " AND NOT (open = ? AND high = ? AND low = ? AND close = ? AND volume = ?)"
)
#: A day the desk judged untrue: its raw row stays in `bar`, but no reader is given it.
WITHDRAW = "INSERT OR IGNORE INTO withdrawn VALUES (?, ?, ?, ?)"
RESTORE = "DELETE FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ? AND at = ?"
#: The close of the nearest day held, not withdrawn, before a day or after it ({}: < DESC, > ASC).
NEXT = (
    "SELECT close FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at {} ? AND at NOT IN"
    " (SELECT at FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ?) ORDER BY at {} LIMIT 1"
)
OTHERS = (
    "SELECT at, open, high, low, close FROM bar WHERE venue = ? AND symbol = ? AND span = ?"
    " AND source != ? AND at >= ? AND at <= ?"
)
SOURCES = (
    "SELECT source, count(*) FROM bar"
    " WHERE venue = ? AND symbol = ? AND span = ? AND at >= ? AND at < ? GROUP BY source"
)
NEWEST = (
    "SELECT at, source FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at >= ? AND at < ?"
    " ORDER BY at DESC LIMIT 1"
)
CLOSES = "SELECT close FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at >= ?"
READ = (
    "SELECT at, open, high, low, close, volume FROM bar"
    " WHERE venue = ? AND symbol = ? AND span = ? AND at >= ? AND at < ?"
    " AND NOT EXISTS (SELECT 1 FROM withdrawn w WHERE w.venue = bar.venue AND"
    " w.symbol = bar.symbol AND w.span = bar.span AND w.at = bar.at) ORDER BY at"
)


class StoreWait(sqlite3.OperationalError):
    """A wait for a store's lock reached its limit: the waiter, the database, the seconds."""


def _tag(file: Path, kind: str = "holder") -> Path:
    """The tag a job leaves beside a database it holds, cleared before it lets go; the one it
    leaves as it closes the store (`Store.close`) is a file of its own, never the holder's."""
    return file.with_name(f"{file.name}.{kind}")


def holder(file: Path) -> str:
    """Who the tags beside a database say holds it, the writer before the job closing it, or
    that none is tagged."""
    for kind in ("holder", "closer"):
        with suppress(FileNotFoundError), _tag(file, kind).open(encoding="utf-8") as tag:
            if words := tag.readline().strip():
                return words
    return "holder unknown"


def _me(doing: str) -> str:
    return f"pid {os.getpid()} job {Path(sys.argv[0]).stem or 'unknown'} {doing}"


def _refused(refusal: sqlite3.OperationalError) -> str:
    """SQLite's words, and the kind of hold where it says one: SQLITE_BUSY_RECOVERY is another
    opener reading back the log of a job that was killed, a hold no tag can name."""
    kind = getattr(refusal, "sqlite_errorname", None) or "SQLITE_BUSY"
    return f"{refusal}" if kind in ("SQLITE_BUSY", "SQLITE_ERROR") else f"{refusal}, {kind}"


#: the bytes of a write-ahead log its closer empties first: SQLite's own checkpoint mark (1,000
#: pages); under it a log is a moment's copy
LOG = 4 << 20


class Store(sqlite3.Connection):
    """A connection to a store's database that never leaves the log to SQLite's own last close
    (RB-357). The last to close a store in WAL mode copies the whole log into it and holds the
    FILE as it does: every opener, a read-only one too, is told 'database is locked', and the
    round's tag has gone by then (21 December 02:55: three jobs in one second, 'holder unknown').
    SQLite copies the log at each commit too, but never past a read still open (the audit's, the
    greenkeeper's), so it is long exactly when a long read ends, and the reader may close last.
    So a long log is copied first as SQLite's PASSIVE checkpoint does it, readers and writers
    going on beside it, and what is left to the close is tagged with who closes."""

    def __init__(self, database: Path, *given: Any, **named: Any) -> None:
        super().__init__(database, *given, **named)
        self.file = database

    def close(self) -> None:
        if not _long(self.file):
            super().close()
            return
        with suppress(sqlite3.Error):  # a store this cannot copy is closed as it always was
            if self.in_transaction:
                self.rollback()
            self.execute("PRAGMA wal_checkpoint(PASSIVE)")
        tag = _tag(self.file, "closer")
        with suppress(OSError):  # a courtesy to the next waiter, as `holding`'s is
            tag.write_text(_me("closing it, its log copied in"), encoding="utf-8")
        try:
            super().close()
        finally:
            with suppress(OSError):
                tag.unlink(missing_ok=True)


def _long(file: Path) -> bool:
    """Whether the database's write-ahead log is over LOG bytes."""
    try:
        return file.with_name(file.name + "-wal").stat().st_size > LOG
    except OSError:  # no log: nothing to copy
        return False


@contextmanager
def holding(
    file: Path, source: str, take: Callable[[], object], what: str = "no lock taken"
) -> Iterator[None]:
    """The one way a job holds a database it writes: `take` takes the lock (a refusal is a
    StoreWait naming the database and the holder's tag), the job tags the lock with its pid, job
    and source, and the tag is cleared as the block ends, while the lock is still held, so it can
    never be the next holder's. A tag that cannot be written or cleared never ends the job."""
    try:
        take()
    except sqlite3.OperationalError as refusal:
        raise StoreWait(
            f"{file}: {what}: {_refused(refusal)} (held by: {holder(file)})"
        ) from refusal
    with suppress(OSError):  # a courtesy to the next waiter: the lock holds without it
        _tag(file).write_text(_me(f"source {source}"), encoding="utf-8")
    try:
        yield
    finally:
        with suppress(OSError):  # a reader holds it open (Windows): the next holder rewrites it
            _tag(file).write_text("", encoding="utf-8")
            _tag(file).unlink(missing_ok=True)


@contextmanager
def named(file: Path, seconds: float) -> Iterator[None]:
    """Run a block that opens or reads the store at file, whose waits SQLite ends after
    `seconds`: if it ends in a locked database, raise StoreWait saying so and who holds it."""
    try:
        yield
    except StoreWait:
        raise
    except sqlite3.OperationalError as refusal:
        if "locked" not in str(refusal) and "busy" not in str(refusal):
            raise
        waiter = f"pid {os.getpid()} ({Path(sys.argv[0]).name or 'python'})"
        raise StoreWait(
            f"{waiter} waited {seconds} seconds for {file}, held by another "
            f"({holder(file)}): {_refused(refusal)}"
        ) from refusal
