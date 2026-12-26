"""bars - THE ONE FAST STORE, hot and deep bars alike: one SQLite file in WAL mode, one writer at a
time, many readers (DAT-04).

A writer works in rounds: what is written lands together when the round ends, or none of it does.
A reader reads the last whole round. A second writer waits its turn, and is refused after WAIT
seconds (NoRound); a reader that must write behind a held write ends in StoreWait (bars_parts.py).
A daily bar is named by its session's day, a five-minute bar by its start, in UTC. Five-minute
bars are kept for good (DAT-11): `keep` saves each evening's, as the archive forgets them. Every
bar is kept with its source, a round being one source's (Source). A fresh source (the archive, the
live IBKR session) restates: a bar takes the place of what is held, a changed day's old bar kept
as a correction. Any other only fills moments and days that hold no bar; where two sources'
five-minute bars for one moment differ, that is counted (`apart`)."""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Collection, Iterable, Iterator, Mapping
from contextlib import ExitStack, closing, contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import bars_read
from desk.bars_form import HOLDING, barred, entered, restated
from desk.bars_parts import CLOSES, NEXT, OTHERS, RESTORE, WITHDRAW, drifted, named
from desk.bars_parts import READ as READ
from desk.bars_parts import StoreWait as StoreWait
from desk.bars_parts import checked as checked
from desk.bars_parts import holder as holder
from desk.bars_parts import holding as holding
from desk.bars_read import HISTORY as HISTORY
from desk.bars_read import LIVE as LIVE
from desk.bars_read import OFF_IBKR as OFF_IBKR
from desk.bars_read import UNDER as UNDER
from desk.bars_read import files as files
from desk.bars_schema import ADD as ADD
from desk.bars_schema import FILL, MARK, MARK_ALL, MARKED, SOURCED
from desk.bars_schema import HOLD as HOLD
from desk.bars_schema import MADE as MADE
from desk.bars_schema import PUT as PUT
from desk.bars_schema import SCHEMA as SCHEMA
from desk.bars_schema import Source as Source
from desk.compare import AGREE as AGREE
from desk.compare import Verdict, judge
from desk.lines import POUND, Line
from desk.spans import DAILY as DAILY
from desk.spans import EPOCH as EPOCH
from desk.spans import FIVE as FIVE
from desk.spans import SPANS, Timed
from desk.spans import Five as Five
from desk.spans import _seconds as _seconds
from desk.store import Bar, Refused

#: A day's close over this many times, or under its share, of a day held beside it is refused.
LEAP = Decimal(3)


def _leap(bar: Bar, close: Decimal) -> bool:
    """The bar's close stands over three times, or under a third, of a neighbouring close."""
    return not close / LEAP <= bar.close <= close * LEAP


#: How near, as a share, a close must stand to a neighbour's by the pound's rate to be refused.
RATE_NEAR = Decimal("0.02")


def _by_rate(bar: Bar, close: Decimal, rate: Decimal) -> bool:
    """The bar's close stands from a neighbouring close by the rate, or one over it."""
    return any(abs(bar.close - want) <= want * RATE_NEAR for want in (close * rate, close / rate))


#: The seconds anyone waits for the file: a writer for the one before it, or SQLite's own log.
WAIT = 5.0
#: The tables and index a read goes through; the marks (changed, rolled) are the writers' alone.
READ_SIDE = frozenset({"bar", "held", "correction", "correction_key", "withdrawn"})


def opened(file: Path, reader: bool = False) -> sqlite3.Connection:
    """The one opener. A writer's: a store whose bar table lacks a column the desk writes is
    refused by name (drifted); a store already made gains any newer table; a short database
    made before its days were marked gains each day it holds as marked, at once (the roll copies
    marked days alone: keeper_live.roll). A reader's writes nothing and takes no write lock, so
    it reads at once whoever holds or migrates the store (WAL never makes a reader wait), unless
    the store lacks a table the read itself goes through: only then does it gain them."""
    one = sqlite3.connect(file, timeout=WAIT, isolation_level=None)
    try:
        with named(file, WAIT):
            names = {name for (name,) in one.execute("SELECT name FROM sqlite_master")}
            lacking = READ_SIDE - names
            if (lacking or not reader) and one.execute(MADE).fetchone() is not None:
                drifted(one, file, reader)
                if file.name != HISTORY and one.execute(MARKED).fetchone() is None:
                    try:
                        with holding(file, "migration", lambda: one.execute("BEGIN IMMEDIATE")):
                            if one.execute(MARKED).fetchone() is None:  # another may have done it
                                for table in SCHEMA:
                                    one.execute(table)
                                one.execute(MARK_ALL)
                        one.execute("COMMIT")  # the tag went first, the lock goes now
                    finally:
                        if one.in_transaction:
                            one.execute("ROLLBACK")
                for table in SCHEMA:
                    one.execute(table)
    except BaseException:
        one.close()
        raise
    return one


#: The store's reads, each opening through `opened` as it is now (a patched one included).
_reads = bars_read.Reads(lambda file, reader: opened(file, reader))
daily, five, timed = _reads.daily, _reads.five, _reads.timed  # a Round's methods share the names
broker_five = _reads.broker_five
oldest, moved_off, total_return = _reads.oldest, _reads.moved_off, _reads.total_return
sources, by_day, newest, bridged, rolled_day = (
    _reads.sources,
    _reads.by_day,
    _reads.newest,
    _reads.bridged,
    _reads.rolled_day,
)


#: A roll-up's bar takes the place of a bar held from its own roll-up source alone: derived
#: data follows its source bars (B3), and a pulled bar of any other source stays.
RESTATE = ADD + (" ON CONFLICT (venue, symbol, span, at) DO UPDATE SET open = excluded.open,"
                " high = excluded.high, low = excluded.low, close = excluded.close,"
                " volume = excluded.volume WHERE bar.source = excluded.source AND"
                " (bar.open, bar.high, bar.low, bar.close, bar.volume) IS NOT"
                " (excluded.open, excluded.high, excluded.low,"
                " excluded.close, excluded.volume)")  # fmt: skip


class NoRound(RuntimeError):
    """No round was begun, or the round is lost, for SQLite's own reason: "database is
    locked" is a store that stayed in another's hands for WAIT seconds, and the refusal names
    the round that held it (its pid, job and source) from the note it left beside the file."""


class Round:
    """One round of a writer, open: what it is given lands when the round ends, each bar
    kept with the round's one source."""

    def __init__(
        self, held: Mapping[str, sqlite3.Connection], source: Source, path: Path, tags: ExitStack
    ) -> None:
        self._held, self._source, self._path, self._tags = held, source, path, tags
        self._begun: set[str] = set()
        self.astray: list[str] = []  #: the days this round refused as in another unit, named
        self._turned: set[tuple[tuple[str, ...], int]] = set()  #: (line key, day) refused so

    def _db(self, home: str) -> sqlite3.Connection:
        """The database of a home, its write lock taken at the round's first use of it: a round
        that never touches one never holds it, so a long write to the one database cannot stop
        a keeper's round on the other (O205)."""
        one = self._held[home]
        if home not in self._begun:

            def take() -> None:
                one.execute("PRAGMA journal_mode = WAL")
                one.execute("PRAGMA synchronous = FULL")
                one.execute("BEGIN IMMEDIATE")

            hold = holding(files(self._path)[home], self._source.value, take, "no round begun")
            try:
                self._tags.enter_context(hold)  # its tag clears as the round ends
            except StoreWait as refusal:
                raise NoRound(str(refusal)) from refusal
            for table in SCHEMA:
                one.execute(table)
            if all(c[1] != "source" for c in one.execute("PRAGMA table_info(bar)")):
                one.execute(SOURCED)
            self._begun.add(home)
        return one

    def dropped(self) -> bool:
        """Whether SQLite itself ended the transaction of a database this round began."""
        return not all(self._held[home].in_transaction for home in self._begun)

    def _put(self) -> str:
        """How this round's source writes a bar for a moment already held."""
        if self._source.value.startswith("rollup:"):
            return RESTATE
        return PUT if self._source.fresh else FILL

    def _write(
        self,
        put: str,
        line: Line,
        span: str,
        bars: Iterable[tuple[int, Bar | Five | Timed]],
    ) -> int:
        """One line's bars of one span, all of them or, if any is refused, none: the round is
        then as it was before, whether or not the caller ends it there. A round that SQLite
        itself has dropped (a full disk) takes no more, and nothing of it lands. It says how many
        bars landed. A daily bar a fresh source changes leaves its old value in `correction`."""
        held = self._db(SPANS[span].home)
        if self.dropped():
            raise NoRound(f"SQLite dropped this round: nothing of it lands, {line.symbol} too")
        key = (line.venue, line.symbol, span)
        if span == DAILY:
            bars = self._in_unit(held, line, key, list(bars))
        prices = [(at, entered(b)) for at, b in bars]
        rows = [(*key, at, *price, self._source.value) for at, price in prices]
        given = len(rows)
        held.execute("SAVEPOINT line")
        try:
            held.execute(HOLD, key)
            if span == DAILY and put == PUT:
                rows = restated(held, self._source.value, key, prices, rows)
            landed = self._landed(held, put, key, rows, SPANS[span].home == FIVE)
        except BaseException:
            if held.in_transaction:
                held.execute("ROLLBACK TO line")
            raise
        held.execute("RELEASE line")
        return landed + given - len(rows)

    def _in_unit(
        self, held: sqlite3.Connection, line: Line, key: tuple[str, ...], given: list[Any]
    ) -> list[Any]:
        """The daily bars whose close is not over three times, nor under a third, of every day
        held either side of them; the others are named in `astray`, never kept. A recorded split,
        move or change of quote, and a day with no neighbour held, are not judged."""
        known = {d for d, _ in line.splits} | {d for d, _ in line.real_moves} | line.requoted
        kept = []
        for at, bar in given:
            sides = (NEXT.format("<", "DESC"), NEXT.format(">", "ASC"))
            rows = [held.execute(side, (*key, at, *key)).fetchone() for side in sides]
            near = [Decimal(row[0]) for row in rows if row]
            if bar.day in known or not near:
                kept.append((at, bar))
                continue
            rate = self._pound(held, line, at)
            if all(_leap(bar, close) for close in near):
                why = "in another unit from the days held either side"
            elif rate and all(_by_rate(bar, close, rate) for close in near):
                why = "the days held beside it moved by the pound's own rate"
            else:
                kept.append((at, bar))
                continue
            self._turned.add((tuple(key), at))
            self.astray.append(
                f"{line.symbol} on {line.venue}: {bar.day} from {self._source.value} is {why}: "
                f"not kept"
            )
        return kept

    @staticmethod
    def _pound(held: sqlite3.Connection, line: Line, at: int) -> Decimal | None:
        """The pound's held rate in dollars on a day, for a plain pound line; else None."""
        if line.currency != "GBP" or line.leverage != 1:
            return None
        row = held.execute(
            "SELECT close FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at = ?",
            (POUND.venue, POUND.symbol, DAILY, at),
        ).fetchone()
        return Decimal(row[0]) if row else None

    @staticmethod
    def _landed(
        held: sqlite3.Connection, put: str, key: tuple[str, ...], rows: list[Any], mark: bool
    ) -> int:
        """How many rows landed; in the short database (mark) each day a row landed in is
        marked changed, the day the roll copies (keeper_live.roll), never a date guessed."""
        if not mark:
            return held.executemany(put, rows).rowcount
        days: dict[int, list[Any]] = {}
        for row in rows:
            days.setdefault(row[3] // SPANS[DAILY].seconds, []).append(row)
        landed = 0
        for day, some in days.items():
            got = held.executemany(put, some).rowcount
            if got:
                held.execute(MARK, (*key, day))
            landed += got
        return landed

    def daily(
        self,
        line: Line,
        bars: Iterable[Bar],
        withdrawn: Iterable[date] = (),
        restored: Iterable[date] = (),
    ) -> None:
        """A line's daily bars from this source, joined by day into what the store holds, and
        none held is ever deleted (B3): a fresh source's bar takes the day of another's, the old
        value kept in `correction` if it differs. A day in `withdrawn` was judged untrue: its row
        stays, marked, unread until a bar given for it lands or it is `restored`: its mark
        lifted, its bar and source as held. A day given twice is refused."""
        if not self._source.fresh:
            raise ValueError(f"{self._source.value} is no fresh source: it restates nothing")
        given = [(b.day.toordinal(), b) for b in bars]
        if len({at for at, _ in given}) < len(given):
            what = f"{line.symbol} on {line.venue}: its history gives a day twice; none kept"
            raise ValueError(what)
        key, held = (line.venue, line.symbol, DAILY), self._db(DAILY)
        refused = barred(held, self._source.value, key, [at for at, _ in given])
        self._write(PUT, line, DAILY, given)
        refused = set(refused) | {at for turned, at in self._turned if turned == key}
        held.execute("SAVEPOINT marks")
        try:  # a day the writer refused keeps its mark: only a bar that lands lifts it
            back = {at for at, _ in given} - refused | {day.toordinal() for day in restored}
            held.executemany(RESTORE, ((*key, at) for at in sorted(back)))
            gone = {day.toordinal() for day in withdrawn} - {at for at, _ in given}
            held.executemany(WITHDRAW, ((*key, at) for at in sorted(gone)))
        except BaseException:
            held.execute("ROLLBACK TO marks")
            raise
        held.execute("RELEASE marks")

    def held(self, line: Line, first: date, last: date) -> dict[date, tuple[Any, ...]]:
        """A line's daily rows held from first to last day, withdrawn or not, under this round's
        lock: each day's open, high, low and close as kept, its volume and its source."""
        key = (line.venue, line.symbol, DAILY, first.toordinal(), last.toordinal())
        return {date.fromordinal(at): row for at, *row in self._db(DAILY).execute(HOLDING, key)}

    def days(self, line: Line, bars: Iterable[Bar]) -> int:
        """More daily bars, and how many landed: as `five`, but for days not moments."""
        put = self._put()
        return self._write(put, line, DAILY, ((bar.day.toordinal(), bar) for bar in bars))

    def five(self, line: Line, bars: Iterable[Five]) -> int:
        """More of a line's five-minute bars, and how many landed. They only gather: from a
        fresh source a bar given again for a moment takes the place of the one held for it;
        from any other a bar lands only on a moment that holds none. No other bar is touched."""
        put = self._put()
        return self._write(put, line, FIVE, ((_seconds(b.start), b) for b in bars))

    def timed(self, line: Line, span: str, bars: Iterable[Timed]) -> int:
        """More of a line's bars of any other span, and how many landed: as `five`."""
        put = self._put()
        return self._write(
            put, line, span, ((_seconds(b.start), b) for b in bars if b.span == span)
        )

    def compare(self, line: Line, bars: Collection[Five]) -> Verdict:
        """How the bars meet the bars held from another source for their own moments (see
        desk.compare): agreeing, the adjusted form of the raw, or a real disagreement."""
        given = {_seconds(bar.start): bar for bar in bars}
        key = (line.venue, line.symbol, FIVE, self._source.value, min(given, default=0))
        rows = self._db(FIVE).execute(OTHERS, (*key, max(given, default=0)))
        return judge(
            line, [(given[at], [Decimal(p) for p in held]) for at, *held in rows if at in given]
        )

    def apart(self, line: Line, bars: Collection[Five]) -> tuple[int, int]:
        """How many of the bars meet a bar held from another source for their own moment, and
        how many of those are no form of it."""
        verdict = self.compare(line, bars)
        return verdict.met, len(verdict.differ)

    def closes(self, line: Line, since: datetime) -> list[Decimal]:
        """The closes of the line's five-minute bars held from since on, this round's too."""
        key = (line.venue, line.symbol, FIVE, _seconds(since))
        return [Decimal(close) for (close,) in self._db(FIVE).execute(CLOSES, key)]


@contextmanager
def writing(path: Path, source: Source = Source.ARCHIVE) -> Iterator[Round]:
    """A source's next round on the store whose short database is at path (its long one beside
    it), made on its first round: the fresh archive's unless an old store is named. The round
    lands as the block ends in each database; if the block fails, nothing of it lands."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        held = {
            span: stack.enter_context(closing(opened(file))) for span, file in files(path).items()
        }
        with held[DAILY], held[FIVE], ExitStack() as tags:  # the tags clear first, locks held
            round_ = Round(held, source, path, tags)
            for home, one in held.items():
                if one.execute(MADE).fetchone() is None:  # a first round makes the database
                    round_._db(home)
            try:
                yield round_
                if round_.dropped():
                    for home in round_._begun:  # SQLite dropped one database's round: none lands
                        held[home].rollback()
            finally:
                for told in round_.astray:
                    sys.stderr.write(f"FAULT {told}\n")


def keep(
    path: Path,
    answers: Mapping[Line, Iterable[Five] | Refused],
    source: Source = Source.ARCHIVE,
) -> dict[Line, tuple[str, ...]]:
    """A source's answers (the archive's unless named) into the store at path, in one round:
    each line's bars that pass the checks, their unit judged against the bars held from the
    same days, and every line's faults. A line the source refused adds nothing this round. A
    bar held stays unless a bar for its own moment passes the checks, and takes its place; where it
    was held from another source and differs, that is counted among the line's faults."""
    faults: dict[Line, tuple[str, ...]] = {}
    with writing(path, source) as round_:
        for line, bars in answers.items():
            if isinstance(bars, Refused):
                faults[line] = (f"the {source.value} refused it: {bars.reason}",)
                continue
            given = list(bars)
            since = min((bar.start for bar in given), default=EPOCH)
            kept, found = checked(line, given, round_.closes(line, since))
            differ = round_.apart(line, kept)[1]
            round_.five(line, kept)
            gave = [f"{differ} bars held from another source differ, and gave way"] * (differ > 0)
            faults[line] = (*found, *gave)
    return faults
