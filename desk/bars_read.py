"""bars_read - THE READS of the fast store and the limit that ends a stuck one, split from
desk/bars.py (which only writes): a caller's rows of one line and span read at one moment of the
store, its last whole round, by the wall clock never held past READ_SECONDS (`within`), and the
one opener of each database (`opened`). desk/bars.py hands each name on, so callers read as
before. A caller that reads thousands of times in a row does so in `one_pass`: one thread and one
connection to each database, held, and an answer given again only while SQLite says that nothing
has been committed to that file (RB-752, RB-822)."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable, Iterable, Iterator
from contextlib import closing, contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from queue import SimpleQueue
from typing import Any, TypeVar

from desk.bars_parts import NEWEST, READ, SOURCES, StoreWait
from desk.bars_schema import HELD, MADE, Source
from desk.lines import REFERENCE, TAG, Line
from desk.spans import DAILY, EPOCH, FIVE, SPANS, Five, Timed, _seconds
from desk.store import Answer, Bar, Older, Refused

HISTORY, LIVE = "market_history.db", "market_live.db"  #: database long, database short (his ruling)
#: The seconds a read of one line's span may run: a whole line's years read in under ten on the
#: PC, while a read with no end held the greenkeeper's passes until killed at 3,300 s (11 Dec).
READ_SECONDS = 120.0  #: by the wall clock, whatever SQLite is waiting on (`within`)


def files(live: Path) -> dict[str, Path]:
    """The store's two databases by the span each holds, given the short one: the long one,
    which holds the daily bars and every span from an hour up, is beside it."""
    return {DAILY: live.with_name(HISTORY), FIVE: live}


T = TypeVar("T")  #: what a bounded piece of work gives


class NeverHeld(LookupError):
    """The store holds nothing at all for the line and span asked, apart from any other fault."""


def within(seconds: float, told: str, work: Callable[[list[sqlite3.Connection]], T]) -> T:
    """Run `work` on a daemon thread of its own and give its answer, or if it has not ended in
    `seconds` by the wall clock, whatever SQLite is doing (a lock, a checkpoint, a read taking no
    step), interrupt the connection it has opened and raise StoreWait with `told`: the caller is
    never held past its limit. `work` is handed a list to put its connection in."""
    held: list[sqlite3.Connection] = []
    answers: list[T] = []
    faults: list[Exception] = []
    # a daemon never holds the process's exit
    worker = threading.Thread(target=_worked, args=(work, held, answers, faults), daemon=True)
    worker.start()
    worker.join(seconds)
    return _ended(seconds, told, held, answers, faults)


def _worked(
    work: Callable[[list[sqlite3.Connection]], T],
    held: list[sqlite3.Connection],
    answers: list[T],
    faults: list[Exception],
) -> None:
    """The work on its own thread: its answer or its fault, kept for the caller."""
    try:
        answers.append(work(held))
    except Exception as fault:  # noqa: BLE001 - every fault is handed to the caller, who raises it
        faults.append(fault)


def _ended(
    seconds: float,
    told: str,
    held: list[sqlite3.Connection],
    answers: list[T],
    faults: list[Exception],
) -> T:
    """How a bounded piece of work ends for its caller: its fault, its answer, or StoreWait."""
    if faults:
        raise faults[0]
    if not answers:
        with suppress(sqlite3.ProgrammingError):  # the read ended that very moment
            for one in held:
                one.interrupt()
        raise StoreWait(f"{told} did not end within {seconds} seconds")
    return answers[0]


@dataclass
class _Kept:
    """A connection held through a pass: the file it opened, the state of the store it has
    answered from (`PRAGMA data_version`) and the answers of that state."""

    db: sqlite3.Connection
    file: tuple[int, int]
    version: int
    answers: dict[tuple[object, ...], list[tuple[Any, ...]]]


def _identity(path: Path) -> tuple[int, int]:
    """Which file the path names now: a store put in another's place is another file."""
    found = path.stat()
    return found.st_dev, found.st_ino


class _Pass:
    """The one thread of a pass and the connections it holds, under `within`'s limit: a read not
    ended in time is told as there, and its thread and connections are given up for new ones."""

    def __init__(self) -> None:
        self.kept: dict[Path, _Kept] = {}
        self._jobs: SimpleQueue[Callable[[], None] | None] = SimpleQueue()
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        self.lost = False

    def _serve(self) -> None:
        while (job := self._jobs.get()) is not None:
            job()
        for kept in self.kept.values():
            kept.db.close()

    def within(self, seconds: float, told: str, work: Callable[[list[sqlite3.Connection]], T]) -> T:
        held: list[sqlite3.Connection] = []
        answers: list[T] = []
        faults: list[Exception] = []
        done = threading.Event()

        def run() -> None:
            try:
                _worked(work, held, answers, faults)
            finally:
                done.set()

        self._jobs.put(run)
        done.wait(seconds)
        self.lost = not done.is_set()
        if self.lost:
            self.end()
        return _ended(seconds, told, held, answers, faults)

    def end(self) -> None:
        """No more reads: the thread closes what it holds, once free to."""
        self._jobs.put(None)


_PASS: ContextVar[list[_Pass] | None] = ContextVar("bars_read_pass", default=None)


@contextmanager
def one_pass() -> Iterator[None]:
    """Reads made in here, on this thread, share one thread and one connection to each database,
    all closed on the way out (within READ_SECONDS). Every read still asks the store whether
    anything was committed since the answers it holds; if so it opens and reads anew."""
    if _PASS.get() is not None:  # a pass inside a pass is the same pass
        yield
        return
    mine: list[_Pass] = []
    token = _PASS.set(mine)
    try:
        yield
    finally:
        _PASS.reset(token)
        for each in mine:
            each.end()
            if not each.lost:
                each.thread.join(READ_SECONDS)


def _began(held: sqlite3.Connection, path: Path) -> None:
    """A read's own moment of the store, refused where no round has landed."""
    held.execute("BEGIN")
    if held.execute(MADE).fetchone() is None:
        raise FileNotFoundError(f"{path}: no round of the store has landed there")


def _version(held: sqlite3.Connection) -> int:
    """SQLite's count that changes when another connection commits; asked inside a read, it is
    of that read's own moment."""
    return int(held.execute("PRAGMA data_version").fetchone()[0])


def _rows(
    held: sqlite3.Connection,
    path: Path,
    key: tuple[str, str, str],
    first: int,
    end: int,
    what: str,
) -> list[tuple[Any, ...]]:
    """A begun read's rows, a span never held refused by name."""
    rows: list[tuple[Any, ...]] = held.execute(what, (*key, first, end)).fetchall()
    if not rows and held.execute(HELD, key).fetchone() is None:
        venue, symbol, span = key
        raise NeverHeld(f"{path}: the store never held {span} bars for {symbol} on {venue}")
    return rows


def _unchanged(kept: _Kept, path: Path, mine: list[sqlite3.Connection]) -> bool:
    """Whether what a held connection has answered still stands: the path names the same file and,
    in a read begun here (and left begun when it does), no commit has landed since. A connection
    that no longer stands is closed."""
    mine.append(kept.db)
    if kept.file == _identity(path):
        _began(kept.db, path)
        if _version(kept.db) == kept.version:
            return True
    kept.db.close()
    return False


def _answered(
    shared: _Pass,
    kept: _Kept | None,
    path: Path,
    asked: tuple[object, ...],
    mine: list[sqlite3.Connection],
) -> list[tuple[Any, ...]] | None:
    """The rows a held connection gave to this ask, if the file is the same and, by one question
    outside any read, nothing has been committed since; else none."""
    if kept is None or asked not in kept.answers or kept.file != _identity(path):
        return None
    mine.append(kept.db)
    if _version(kept.db) != kept.version:
        return None
    _put_back(shared, path, kept)
    return kept.answers[asked]


def _put_back(shared: _Pass, path: Path, kept: _Kept) -> None:
    """End the read, so no writer or checkpoint is held back, and keep the connection."""
    kept.db.rollback()
    shared.kept[path] = kept


UNDER = READ.replace("NOT EXISTS", "EXISTS")  #: the bars held under a withdrawn mark
#: The bars the paper broker sent, or rolled up here from held bars: never another source's.
BROKERS_ONLY = READ.replace(
    " ORDER BY at", f" AND (source = '{Source.IBKR.value}' OR source LIKE 'rollup:%') ORDER BY at"
)
#: The days a bar the broker gave was replaced by another source's, the broker's kept in correction.
OFF_IBKR = (
    "SELECT DISTINCT k.at FROM correction k"
    " CROSS JOIN bar b ON b.venue = k.venue AND b.symbol = k.symbol"
    " AND b.span = k.span AND b.at = k.at"
    " WHERE k.venue = ? AND k.symbol = ? AND k.span = ? AND k.at >= ? AND k.at < ?"
    " AND k.source = 'IBKR' AND k.replaced_by != k.source"
    " AND b.source != k.source ORDER BY k.at"
).replace("IBKR", Source.IBKR.value)

#: Each day a line holds with the source that gave it, withdrawn or not.
BY_DAY = (
    "SELECT at, source FROM bar"
    " WHERE venue = ? AND symbol = ? AND span = ? AND at >= ? AND at < ?"
)

#: A line's oldest bar of the broker's, by the span's moment.
OLDEST = (
    "SELECT source, min(at) FROM bar WHERE venue = ? AND symbol = ? AND span = ?"
    " AND at >= ? AND at < ? GROUP BY source"
)


def bridge(fives: Iterable[Five], after: date, before: date) -> list[Bar]:
    """A daily bar for each day between two, of that day's five-minute bars: the first open,
    the highest high, the lowest low, the last close, the volumes."""
    days: dict[date, list[Five]] = {}
    for five_ in sorted(fives, key=lambda bar: bar.start):
        if after < five_.start.date() < before:
            days.setdefault(five_.start.date(), []).append(five_)
    return [
        Bar(
            day,
            got[0].open,
            max(b.high for b in got),
            min(b.low for b in got),
            got[-1].close,
            sum(b.volume for b in got),
        )
        for day, got in days.items()
    ]


@dataclass(frozen=True)
class Reads:
    """The store's reads, each through the opener given: the last whole round, time-limited."""

    door: Callable[[Path, bool], sqlite3.Connection]

    def _read(
        self, path: Path, line: Line, span: str, first: int, end: int, what: str = READ
    ) -> list[tuple[Any, ...]]:
        """A line's rows of one span from first up to end, oldest first, read at one moment of the
        store: its last whole round."""
        key, path = (line.venue, line.symbol, span), files(path)[SPANS[span].home]
        if not path.is_file():
            raise FileNotFoundError(f"{path}: no store has been written there")

        def read(mine: list[sqlite3.Connection]) -> list[tuple[Any, ...]]:
            with closing(self.door(path, True)) as held:
                mine.append(held)
                _began(held, path)
                return _rows(held, path, key, first, end, what)

        told = (
            f"{path}: the read of {span} bars for {line.symbol} on {line.venue} "
            f"from {first} to {end}"
        )
        running = _PASS.get()
        if running is None:
            return within(READ_SECONDS, told, read)
        if not running or running[-1].lost:
            running.append(_Pass())
        again = partial(self._kept, running[-1], path, key, first, end, what)
        return running[-1].within(READ_SECONDS, told, again)

    def _fresh(self, path: Path, mine: list[sqlite3.Connection]) -> _Kept:
        """A new connection, begun, with the state of the store it will answer from."""
        kept = _Kept(self.door(path, True), _identity(path), 0, {})
        mine.append(kept.db)
        _began(kept.db, path)
        kept.version = _version(kept.db)
        return kept

    def _kept(
        self,
        shared: _Pass,
        path: Path,
        key: tuple[str, str, str],
        first: int,
        end: int,
        what: str,
        mine: list[sqlite3.Connection],
    ) -> list[tuple[Any, ...]]:
        """The same rows on a pass's held connection: opened anew unless the file is the same and
        nothing has been committed to it since that connection's first read."""
        kept, asked = shared.kept.pop(path, None), (key, first, end, what)
        if (again := _answered(shared, kept, path, asked, mine)) is not None:
            return again
        try:
            if kept is None or not _unchanged(kept, path, mine):
                kept = self._fresh(path, mine)
            rows = kept.answers.get(asked)
            if rows is None:
                rows = kept.answers[asked] = _rows(kept.db, path, key, first, end, what)
        except LookupError:  # a span never held: the connection is as good as before
            if kept is not None:
                _put_back(shared, path, kept)
            raise
        except BaseException:
            if kept is not None:
                kept.db.close()
            raise
        _put_back(shared, path, kept)
        return rows

    def daily(
        self, path: Path, line: Line, what: str = READ, since: date = date.min
    ) -> tuple[Bar, ...]:
        """A line's daily history from since (its whole history unless said), oldest first, only
        those days read from the store (O359); with UNDER, its days withdrawn instead."""
        rows = self._read(path, line, DAILY, since.toordinal(), date.max.toordinal() + 1, what)
        return tuple(
            Bar(date.fromordinal(at), Decimal(o), Decimal(h), Decimal(lo), Decimal(c), volume)
            for at, o, h, lo, c, volume in rows
        )

    def oldest(self, path: Path, line: Line, span: str) -> datetime | None:
        """The moment of a line's oldest bar of an intraday frame (5m, 1m...) that the broker
        gave (a pull walks back from it), none if the store holds none or never held it."""
        try:
            got = self._read(path, line, FIVE if span == "5m" else span, 0, 2**62, OLDEST)
        except (FileNotFoundError, LookupError):  # reason: no store, no frame: nothing to walk from
            return None
        first = dict(got).get(Source.IBKR.value)
        return None if first is None else EPOCH + timedelta(seconds=first)

    def moved_off(self, path: Path, line: Line) -> list[date]:
        """The days a line's daily bar is served from another source over the one the broker gave,
        the broker's kept in `correction`: each breaks IBKR first (B3), so a store holds none."""
        return [date.fromordinal(at) for (at,) in self._read(path, line, DAILY, 0, 2**62, OFF_IBKR)]

    def total_return(self, path: Path, line: Line) -> tuple[Bar, ...]:
        """A line's daily history with its dividends kept in (UNI-07): a reference series' adjusted
        twin, as the archive adjusts it; any other line as held."""
        return self.daily(
            path,
            replace(line, symbol=line.symbol + TAG, adjusted=True) if line in REFERENCE else line,
        )

    def five(self, path: Path, line: Line, since: datetime, until: datetime) -> tuple[Five, ...]:
        """A line's five-minute bars starting from since up to, not including, until, oldest
        first: its last week is the seven days up to now."""
        return self._fives(path, line, since, until, READ)

    def broker_five(
        self, path: Path, line: Line, since: datetime, until: datetime
    ) -> tuple[Five, ...]:
        """The same bars, only those the paper broker sent (or rolled up from them): what a live
        round decides on, so a free-archive price can never become a trade."""
        return self._fives(path, line, since, until, BROKERS_ONLY)

    def _fives(
        self, path: Path, line: Line, since: datetime, until: datetime, what: str
    ) -> tuple[Five, ...]:
        """A line's five-minute bars read with the query given."""
        rows = self._read(path, line, FIVE, _seconds(since), _seconds(until), what)
        return tuple(
            Five(EPOCH + timedelta(seconds=at), Decimal(o), Decimal(h), Decimal(lo), Decimal(c), v)
            for at, o, h, lo, c, v in rows
        )

    def timed(
        self, path: Path, line: Line, span: str, since: datetime, until: datetime
    ) -> tuple[Timed, ...]:
        """A line's bars of one span from since up to, not including, until, oldest first."""
        rows = self._read(path, line, span, _seconds(since), _seconds(until))
        return tuple(
            Timed(
                span,
                EPOCH + timedelta(seconds=at),
                Decimal(o),
                Decimal(h),
                Decimal(lo),
                Decimal(c),
                v,
            )
            for at, o, h, lo, c, v in rows
        )

    def sources(self, path: Path, line: Line, span: str) -> dict[Source, int]:
        """How many of a line's bars of one span the store holds from each source."""
        return {
            Source(name): count for name, count in self._read(path, line, span, 0, 2**62, SOURCES)
        }

    def by_day(self, path: Path, line: Line) -> dict[date, Source]:
        """Each daily bar a line holds, withdrawn or not, with the source that gave it."""
        got = self._read(path, line, DAILY, 0, 2**62, BY_DAY)
        return {date.fromordinal(at): Source(name) for at, name in got}

    def newest(self, path: Path, line: Line, span: str) -> tuple[int, Source] | None:
        """A line's newest bar of one span: its moment (a daily bar's day as an ordinal, else
        seconds since EPOCH) and its source; none if it holds no bar."""
        got = self._read(path, line, span, 0, 2**62, NEWEST)
        return (got[0][0], Source(got[0][1])) if got else None

    def bridged(
        self, path: Path, line: Line, day: date, shelf: Older, *given: Answer | None
    ) -> Older:
        """The shelf with a daily bar bridged from the five-minute bars held, for each session of
        the thirty days before day that the shelf and every answer lack (a line trading too thinly
        for any daily source to hold each day: 3LGO). Nothing held: the shelf as it was."""
        held = {b.day for b in shelf or ()}
        held |= {b.day for one in given if one and not isinstance(one, Refused) for b in one}
        first = day - timedelta(30)
        try:
            fives = self.five(
                path,
                line,
                datetime.combine(first, time(), UTC),
                datetime.combine(day, time(), UTC),
            )
        except (LookupError, FileNotFoundError):
            return shelf  # no five-minute bar was ever kept for the line
        fills = [b for b in bridge(fives, first - timedelta(1), day) if b.day not in held]
        return [*(shelf or ()), *fills] if fills else shelf

    def rolled_day(self, path: Path, line: Line, day: date) -> Answer:
        """The day's bar built from the five-minute bars held for it, or why none can be."""
        start = datetime.combine(day, time(), UTC)
        try:
            fives = self.five(path, line, start, start + timedelta(1))
        except (LookupError, FileNotFoundError):
            return Refused("no five-minute bar was ever kept for the line")
        return bridge(fives, day - timedelta(1), day + timedelta(1)) or Refused(
            "no five-minute bar held for the day"
        )
