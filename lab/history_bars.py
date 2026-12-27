"""history_bars - THE LADDER'S BARS FROM THE HISTORY DATABASE (R-RUNNER-222, 16 November 2026).
Every set of the ladder (EPON, leveraged, first) reads its daily bars, its lines and the pound
per dollar from market_history.db alone, where `lab/universe_history.py` put them: no
grid/store folder, no market_live.db. A line the database lacks is named, never guessed."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from contextlib import closing
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from functools import lru_cache, partial
from pathlib import Path
from typing import TypeVar, overload

from desk import bars
from desk.bars_read import NeverHeld as StoreNeverHeld
from desk.lines import Line
from desk.spans import EPOCH, SPANS, Five, Timed
from desk.store import Bar
from lab import ladder, universe
from lab.batch import Bars

FACTS = "SELECT at, value FROM fact WHERE kind = 'macro' AND subject = ? ORDER BY at"
HELD = "SELECT venue, symbol FROM held WHERE span = ?"
T = TypeVar("T")
VAULT = timedelta(days=365)  #: the last year before the window's end, sealed from every judging run
SEALED_TO = ladder.END - VAULT  #: the last day a sealed door gives: one date for every line
READS = tuple(n for n, s in SPANS.items() if s.seconds >= SPANS[bars.FIVE].seconds)  #: 5m to 1wk


def database(home: Path) -> Path:
    """The store's short database in the data folder; the long one, market_history.db, is
    beside it, and is the only one read here."""
    return home / bars.LIVE


def lines(home: Path, among: Sequence[Line] = universe.UNIVERSE) -> tuple[Line, ...]:
    """The lines of a list, the research list unless named, that the history database holds daily
    bars for, in the list's order."""
    file = bars.files(database(home))[bars.DAILY]
    if not file.is_file():
        raise FileNotFoundError(f"{file}: no history database to take the ladder's lines from")
    with closing(sqlite3.connect(file)) as held:
        kept = set(held.execute(HELD, (bars.DAILY,)).fetchall())
    return tuple(line for line in among if (line.venue, line.symbol) in kept)


class NeverHeld(ValueError):
    """The store's "never held" for a line or span: a cell's failure like any lack (`_named`),
    told apart so a walk over many lines can name that one and go on."""


class Daily:
    """The ladder's daily door: called, a line's bars on total return (`bars.total_return`: a
    reference line's dividend-adjusted twin), as every cell reads them; `traded`, its prices as
    traded, for an author who counted on them (`reproduce.Figure.traded`). Each up to the
    window's end (`ladder.END`), or, sealed, to `SEALED_TO`, a year before it, which
    `judge_trial.open_last_year` alone lifts. A line the store lacks is a ValueError naming it."""

    def __init__(self, path: Path, sealed: bool = False) -> None:
        self.path = path
        self.end = SEALED_TO if sealed else ladder.END  #: sealed: a judging run's, never the vault
        self._read = lru_cache(maxsize=4)(partial(self._held, bars.total_return))

    def __call__(self, line: Line) -> Sequence[Bar]:
        return self._read(line)

    def traded(self, line: Line) -> Sequence[Bar]:
        """The line's daily bars as traded, dividends never added back."""
        return self._held(bars.daily, line)

    def _held(self, served: Callable[[Path, Line], Sequence[Bar]], line: Line) -> Sequence[Bar]:
        def read() -> list[Bar]:
            return [bar for bar in served(self.path, line) if bar.day <= self.end]

        return _named(read)


@overload
def reader(home: Path, *, sealed: bool = False) -> Bars:
    """Each line's daily bars, the ladder's, typed as a set reads them."""


@overload
def reader(
    home: Path, span: str, *, sealed: bool = False
) -> Callable[[Line], Sequence[Bar | Five | Timed]]:
    """Each line's bars of the span named."""


def reader(
    home: Path, span: str = bars.DAILY, *, sealed: bool = False
) -> Callable[[Line], Sequence[Bar | Five | Timed]]:
    """Each line's bars of one span, 5m to 1wk, each span's window as the store holds it, up to
    the window's end point in time (a bar not finished by `ladder.END`'s close is never served),
    daily bars through `Daily`, as a worker makes them for itself; a span or a line the store
    lacks is the reading cell's failure, a ValueError naming it (`ladder.FAILED`), and a span
    outside `READS` (one under five minutes, or one no store holds) is refused here, naming the
    spans it reads (B3, LAD-13)."""
    if span not in READS:
        raise ValueError(f"{span!r} is no span the ladder reads: one of {', '.join(READS)}")
    path = database(home)
    if sealed and span != bars.DAILY:
        raise ValueError(f"{span!r}: only the daily door can be sealed from the vault")
    if span == bars.DAILY:
        return Daily(path, sealed)
    until = datetime.combine(ladder.END + timedelta(1), time(), UTC)
    last = until - timedelta(seconds=SPANS[span].seconds)  #: the last start finished by then

    def read(line: Line) -> Sequence[Five | Timed]:
        if span == bars.FIVE:
            return _named(lambda: bars.five(path, line, EPOCH, last + timedelta(seconds=1)))
        return _named(lambda: bars.timed(path, line, span, EPOCH, last + timedelta(seconds=1)))

    return lru_cache(maxsize=4)(read)


def _named(read: Callable[[], T]) -> T:
    """What a read gives, the store's word for a line or span it never held a ValueError."""
    try:
        return read()
    except StoreNeverHeld as lacked:
        raise NeverHeld(str(lacked)) from lacked
    except LookupError as lacked:
        raise ValueError(str(lacked)) from lacked


def holes(home: Path) -> dict[Line, tuple[date, ...]]:
    """R-RUNGS-40: each research line's holes over its whole daily history, from its first bar
    to its last, by the one rule the ladder's pre-flight refuses a set on (`Line.holes`), for the
    greenkeeper to fill through the one writer; a line with none is left out."""
    path, found = database(home), dict[Line, tuple[date, ...]]()
    for line in lines(home):
        days = [bar.day for bar in bars.daily(path, line)]
        if days and (missing := line.holes(days, days[0], days[-1])):
            found[line] = tuple(missing)
    return found


def facts(home: Path, series: str) -> dict[date, Decimal]:
    """One macro series' observations from the history database's facts, by day. Read only; a
    database without facts, or a day holding two values, raises naming the series."""
    file = bars.files(database(home))[bars.DAILY]
    if not file.is_file():
        raise FileNotFoundError(f"{file}: no history database to take {series} from")
    with closing(sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True)) as held:
        rows = held.execute(FACTS, (series,)).fetchall()
    found = {date.fromisoformat(at): Decimal(value) for at, value in rows}
    if len(found) != len(rows):
        raise ValueError(f"{series}: a day holds two values in the history database")
    return found


def pounds(home: Path) -> dict[date, Decimal]:
    """Pounds per dollar for each day, by the ladder's one rule, from the pound's closes in the
    history database; a database without the pound raises LookupError naming it."""
    path = database(home)
    return ladder.rates(
        lambda pound, before: [b for b in bars.daily(path, pound) if b.day < before]
    )
