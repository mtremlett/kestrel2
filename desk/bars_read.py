"""bars_read - THE READS of the fast store and the limit that ends a stuck one, split from
desk/bars.py (which only writes): a caller's rows of one line and span read at one moment of the
store, its last whole round, by the wall clock never held past READ_SECONDS (`within`), and the
one opener of each database (`opened`). desk/bars.py hands each name on, so callers read as
before."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable, Iterable
from contextlib import closing, suppress
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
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


def within(seconds: float, told: str, work: Callable[[list[sqlite3.Connection]], T]) -> T:
    """Run `work` on a daemon thread of its own and give its answer, or if it has not ended in
    `seconds` by the wall clock, whatever SQLite is doing (a lock, a checkpoint, a read taking no
    step), interrupt the connection it has opened and raise StoreWait with `told`: the caller is
    never held past its limit. `work` is handed a list to put its connection in."""
    held: list[sqlite3.Connection] = []
    answers: list[T] = []
    faults: list[Exception] = []

    def run() -> None:
        try:
            answers.append(work(held))
        except Exception as fault:  # noqa: BLE001 - every fault is handed to the caller, who raises it
            faults.append(fault)

    worker = threading.Thread(target=run, daemon=True)  # a daemon never holds the process's exit
    worker.start()
    worker.join(seconds)
    if faults:
        raise faults[0]
    if not answers:
        with suppress(sqlite3.ProgrammingError):  # the read ended that very moment
            for one in held:
                one.interrupt()
        raise StoreWait(f"{told} did not end within {seconds} seconds")
    return answers[0]


UNDER = READ.replace("NOT EXISTS", "EXISTS")  #: the bars held under a withdrawn mark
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
                held.execute("BEGIN")
                if held.execute(MADE).fetchone() is None:
                    raise FileNotFoundError(f"{path}: no round of the store has landed there")
                rows: list[tuple[Any, ...]] = held.execute(what, (*key, first, end)).fetchall()
                if not rows and held.execute(HELD, key).fetchone() is None:
                    raise LookupError(
                        f"{path}: the store never held {span} bars for "
                        f"{line.symbol} on {line.venue}"
                    )
            return rows

        told = (
            f"{path}: the read of {span} bars for {line.symbol} on {line.venue} "
            f"from {first} to {end}"
        )
        return within(READ_SECONDS, told, read)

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
        rows = self._read(path, line, FIVE, _seconds(since), _seconds(until))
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
