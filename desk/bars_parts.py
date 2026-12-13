"""bars_parts - what lets a five-minute bar into the fast store, split from desk/bars.py: each
bar judged on its own against its venue's calendar, then the line's bars against one another
and the closes held (DAT-11). desk/bars.py imports `checked` and passes it on.

A WAIT FOR THE STORE'S LOCK IS NAMED (R-RUNNER-329). SQLite's busy timeout (bars.WAIT, 5
seconds, far below the 240 a job is given) ends a wait for a file another holds; what it raises
says only "database is locked". `named` tells that end as it was: who waited, for which
database, how long. SQLite does not say who holds a lock: `holding` tags the file, `named` reads it.
No retry: the one wait ends in the one error."""

from __future__ import annotations

import os
import sqlite3
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from statistics import median_low
from typing import TypeVar

from desk import venues
from desk.lines import Line
from desk.spans import Five, Timed
from desk.store import FAR, JUMP, STRETCH

B = TypeVar("B", bound=Five | Timed)  #: a bar of the five-minute kind or of any other span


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


def holder(file: Path) -> str:
    """Who the newest tag beside a database says holds it, or that none is noted. Each holder
    has a tag of its own (its pid), so no job ever clears another's."""
    best, newest = "holder unknown", -1.0
    for tag in file.parent.glob(f"{file.name}.*.holder"):
        try:
            stamp = tag.stat().st_mtime
            words = tag.read_text(encoding="utf-8").strip()  # bounded: a one-line tag
        except OSError:  # cleared or replaced as it was read: it names no one
            continue
        if words and stamp >= newest:
            best, newest = words, stamp
    return best


@contextmanager
def named(file: Path, seconds: float) -> Iterator[None]:
    """Run a block that opens or reads the store at file, whose waits SQLite ends after
    `seconds`: if it ends in a locked database, raise StoreWait saying so, and who holds it."""
    try:
        yield
    except StoreWait:
        raise
    except sqlite3.OperationalError as refusal:
        if "locked" not in str(refusal) and "busy" not in str(refusal):
            raise
        waiter = f"pid {os.getpid()} ({Path(sys.argv[0]).name or 'python'})"
        raise StoreWait(
            f"{waiter} waited {seconds} seconds for {file}, held by another ({holder(file)}): "
            f"{refusal}"
        ) from refusal


@contextmanager
def holding(file: Path, source: str, seconds: float, take: Callable[[], object]) -> Iterator[None]:
    """The one block that holds a store's write lock: `take` it (a refusal is the named StoreWait,
    its holder read from the tag), tag the file with who holds it, and on leaving clear the tag.
    Enter it before the lock's own commit block, so the tag goes after the lock is let go. Each
    holder writes and clears its own tag alone; the holder, alone, sweeps the stale ones. A tag
    that cannot be written is no reason to end the round: the hold goes on, unnamed."""
    with named(file, seconds):
        take()
    own = file.with_name(f"{file.name}.{os.getpid()}.holder")
    words = f"pid {os.getpid()} job {Path(sys.argv[0]).stem or 'unknown'} source {source}"
    with suppress(OSError):  # a reader holds a tag open (Windows): the tag is for waiters only
        for stale in file.parent.glob(f"{file.name}.*.holder"):
            if stale != own:
                stale.unlink(missing_ok=True)
        own.write_text(words, encoding="utf-8")
    try:
        yield
    finally:
        with suppress(OSError):  # a reader holds it open: the next holder's sweep takes it
            own.write_text("", encoding="utf-8")  # emptied in place: needs no delete right
            own.unlink(missing_ok=True)
