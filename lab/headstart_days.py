"""headstart_days - THE OLD DATABASE'S DAILY ROWS (R-RUNNER-37, 14 November 2026).
mark_the_trend.db holds SPY from 1993 and more, daily and intraday mixed. Only its table ohlcv's
rows of timeframe 1d are read, opened read-only; its quarantine and unit-drift tables never are.
Each line's rows pass the one store's checks, joined to the days the fast store holds, and enter
under Source.MTT_DB on the days that hold no bar: a fresh bar wins, and each held day that
differs is said. A line already in is not read again, so a run is resumable (`python -m
lab.headstart_days`). stooq_store's daily parquet (market=uk|us) enters the same way under
Source.STOOQ_DAILY, rows it marks OK only; stooq_store_matrix's 1d arrays likewise, under
Source.MATRIX_DAILY, a row with a hole left; ibkr_store's daily parquet (the same form, a
fetch record beside each file) under Source.IBKR_DAILY; mark_the_trend's Stooq files (a file a
line, <SYMBOL>.d.parquet or <SYMBOL>.L.parquet) under Source.TREND_DAILY. Old rows that are
the adjusted form of the as-traded days held are refused whole by the one store's check against
them, and said. The yardsticks first, then the lines, then the research list. `python -m
lab.headstart_days gaps` is the nightly quality job with local Stooq behind the broker (`gaps`).
`python -m lab.headstart_days old NAME... [WRITE]` tells the named funds' old days against the
archive, each asked once from its first old day; WRITE as the last word replaces them."""

from __future__ import annotations

import os
import sqlite3
import sys
import zipfile
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from http.client import HTTPException
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pyarrow.parquet as pq  # type: ignore[import-untyped]  # ships no stubs

from desk import archive, backfill, bars, daily_local, keeper, quality, store
from desk.bars import Source
from desk.daily_local import NoFile, NoUnit
from desk.lines import LINES, TAG, Line
from desk.store import STRETCH, Answer, Bar
from lab import headstart, universe
from lab.card_board import OPENS_AGREE

ROWS = "SELECT ts, open, high, low, close, volume FROM ohlcv WHERE ticker = ? AND timeframe = '1d'"
YARDSTICKS = ("SPY", "QQQ", "ISF", "VUAG")
PENCE = Decimal("0.01")
BESIDE = 7  #: days apart that an old row and an archive row still stand beside each other
QUARTER_APART = Decimal(
    "0.25"
)  #: a replaced line's old and archive closes may not be further apart
PRICED = ("ts", "open", "high", "low", "close", "volume", "row_state")  #: stooq_store's columns
ROWS_TAKEN = "old_rows_done.txt"  #: the research lines `research` has taken, beside the store
WRITE = "WRITE"  #: the last word that lets `old NAME...` write; without it, `old` only tells
Rows = Callable[[Line, Path], list[Bar]]


def order() -> list[Line]:
    """The yardsticks, the other lines, the ladder's funds, then the research list, each once."""
    every = dict.fromkeys((*LINES, *universe.BROADS, *universe.UNIVERSE))
    first = [line for line in LINES if line.symbol in YARDSTICKS]
    return [*first, *(line for line in every if line not in first)]


def _d(x: float | str) -> Decimal:
    return Decimal(str(x))


def rows(line: Line, old: Path) -> list[Bar]:
    """A line's daily rows in the old database, as it names the line; a row with a hole is left."""
    got = headstart.asked(old, ROWS, line.symbol + archive.SUFFIX[line.venue])
    return [
        Bar(date.fromisoformat(at[:10]), _d(o), _d(h), _d(lo), _d(c), int(v))
        for at, o, h, lo, c, v in got
        if None not in (o, h, lo, c, v)
    ]


def stooq_rows(line: Line, folder: Path) -> list[Bar]:
    """A line's daily rows in stooq_store (freq=d/market=../ticker=SYM.MKT/part.parquet): only
    those it marks OK, a day by its stamp's UTC date; none held is refused."""
    market = headstart.MARKET[line.venue]
    file = folder / f"freq=d/market={market.lower()}/ticker={line.symbol}.{market}/part.parquet"
    if not file.is_file():
        raise NoFile(f"{file.parent.name} holds no daily row of {line.symbol}")
    table = pq.ParquetFile(file).read(columns=list(PRICED))
    return [
        Bar(at.date(), _d(o), _d(h), _d(lo), _d(c), int(v))
        for at, o, h, lo, c, v, state in zip(*(table[k].to_pylist() for k in PRICED), strict=True)
        if state == "OK" and None not in (o, h, lo, c, v)
    ]


def _local_rows(line: Line, folder: Path, path: Path) -> list[Bar]:
    """A line's OK rows in stooq_store in the line's currency, by the unit the days the database
    at path holds prove (`_scaled`, as `one` writes them): Stooq quotes London in pence."""
    held = list(backfill._held(path, line))  # noqa: SLF001  # the filler's one read of a line
    return _scaled(line, stooq_rows(line, folder), held)


def local(register: Path, path: Path) -> backfill.Ask:
    """The gap filler's local source for the database at path: the one stooq_store the register
    tags IMPORT, a line's day answered by its OK row in the line's currency (desk/ reads no
    parquet, so the rows are read here)."""
    found = [
        p for p in headstart.imports(register) if _daily(p) and form(p)[0] is Source.STOOQ_DAILY
    ]
    if len(found) != 1:
        raise ValueError(f"{register} tags {len(found)} stooq_store daily folders IMPORT, not one")
    return daily_local.ask(partial(_local_rows, folder=found[0], path=path))


def matrix_rows(line: Line, folder: Path) -> list[Bar]:
    """A line's daily rows in the old desk's matrices (<SYMBOL>.<UK|US>_1d: an array of day
    stamps in milliseconds and one of opens, highs, lows, closes, volumes); a day by its stamp."""
    name = headstart._named(line, "1d")  # noqa: SLF001  # the matrices' one naming
    if not (folder / f"{name}_ts.npy").is_file():
        raise ValueError(f"{folder.name} holds no daily matrix of {line.symbol}")
    stamps = np.load(folder / f"{name}_ts.npy").tolist()
    table = np.load(folder / f"{name}_ohlcv.npy").T
    return [
        Bar((bars.EPOCH + timedelta(milliseconds=at)).date(), _d(o), _d(h), _d(lo), _d(c), int(v))
        for at, (o, h, lo, c, v) in zip(stamps, table, strict=True)
        if np.isfinite((o, h, lo, c, v)).all()
    ]


def trend_rows(line: Line, folder: Path) -> list[Bar]:
    """A line's daily rows in mark_the_trend's Stooq folder (<SYMBOL>.d.parquet, <SYMBOL>.L.parquet
    in London: Open, High, Low, Close, Volume and the day's DATE); a row with a hole is left."""
    file = folder / f"{line.symbol}{archive.SUFFIX[line.venue] or '.d'}.parquet"
    if not file.is_file():
        raise ValueError(f"{folder.name} holds no daily file of {line.symbol}")
    columns = ("DATE", "Open", "High", "Low", "Close", "Volume")
    table = pq.ParquetFile(file).read(columns=list(columns))
    return [
        Bar(at.date(), _d(o), _d(h), _d(lo), _d(c), int(v))
        for at, o, h, lo, c, v in zip(*(table[k].to_pylist() for k in columns), strict=True)
        if None not in (o, h, lo, c, v)
    ]


def raw_rows(line: Line, folder: Path) -> list[Bar]:
    """A line's daily rows in the newest dated folder of Stooq's raw zips under folder: its one
    text file (<symbol>.uk.txt) of ticker, span, date, time, prices, volume; a row with a hole
    or a number that is none is left."""
    market = headstart.MARKET[line.venue].lower()
    zips = sorted(folder.glob(f"*/d_{market}_txt*.zip"))
    if not zips:
        raise ValueError(f"{folder.name} holds no zip of {market} daily bars")
    with zipfile.ZipFile(zips[-1]) as opened:
        name = f"/{line.symbol.lower()}.{market}.txt"
        found = [m for m in opened.namelist() if m.endswith(name)]
        if len(found) != 1:
            raise ValueError(f"{zips[-1].name} holds {len(found)} files of {line.symbol}, not one")
        cells = [row.split(",") for row in opened.read(found[0]).decode().splitlines()[1:]]
    return [
        Bar(
            datetime.strptime(c[2], "%Y%m%d").date(),
            _d(c[4]),
            _d(c[5]),
            _d(c[6]),
            _d(c[7]),
            int(float(c[8])),
        )
        for c in cells
        if len(c) > 8 and all(c[2:9])
    ]


def _daily(where: Path) -> bool:
    """A folder of daily rows: stooq_store's, the matrices', mark_the_trend's or the raw zips'."""
    return (
        next(where.glob("*/d_*_txt*.zip"), None) is not None
        or (where / "freq=d").is_dir()
        or next(where.glob("*_1d_ts.npy"), None) is not None
        or next(where.glob("*.d.parquet"), None) is not None
    )


def form(where: Path) -> tuple[Source, Rows]:
    """An old store's daily source and reader by its form (database, Stooq, ibkr, matrices)."""
    if where.suffix == ".db":
        return Source.MTT_DB, rows
    if (where / "freq=d").is_dir():  # only ibkr_store keeps a fetch record beside its bars
        found = next((where / "freq=d").glob("*/*/fetch.json"), None)
        return (Source.IBKR_DAILY if found else Source.STOOQ_DAILY), stooq_rows
    if next(where.glob("*.d.parquet"), None) is not None:
        return Source.TREND_DAILY, trend_rows
    if next(where.glob("*/d_*_txt*.zip"), None) is not None:
        return Source.STOOQ_RAW, raw_rows
    if _daily(where):
        return Source.MATRIX_DAILY, matrix_rows
    raise ValueError(f"{where}: no daily reader for a store of this form")


def _unit(line: Line, mine: list[Bar], held: list[Bar]) -> Decimal:
    """The number the old rows are multiplied by to be in the line's currency: a line quoted in
    pence may be kept in pounds or pence, which only the days both hold can tell."""
    if line.currency not in archive.PENCE:
        return Decimal(1)
    close = {bar.day: bar.close for bar in held}
    fits = {u: 0 for u in (Decimal(1), PENCE)}
    for bar in mine:
        for unit in fits:
            fits[unit] += (
                bar.day in close
                and abs(bar.close * unit - close[bar.day]) <= STRETCH * close[bar.day]
            )
    best = max(fits, key=lambda unit: fits[unit])
    if not fits[best]:
        raise NoUnit(f"{line.symbol}: no day held to prove the unit of its old prices")
    return best


def _scaled(line: Line, mine: list[Bar], held: list[Bar]) -> list[Bar]:
    """The old rows in the line's currency, by the unit the days held prove (`_unit`)."""
    unit = _unit(line, mine, held)
    return [
        Bar(b.day, b.open * unit, b.high * unit, b.low * unit, b.close * unit, b.volume)
        for b in mine
    ]


def _prices(bar: Bar) -> tuple[Decimal, ...]:
    return bar.open, bar.high, bar.low, bar.close


def _differ(kept: list[Bar], held: list[Bar]) -> str:
    """How many of the held days the old rows disagree on, any of the four prices further apart
    than the store lets two sources be."""
    old = {bar.day: _prices(bar) for bar in kept}
    pairs = [(old[b.day], _prices(b)) for b in held if b.day in old]
    far = sum(any(abs(x - y) > bars.AGREE * y for x, y in zip(a, b, strict=True)) for a, b in pairs)
    return f"{far} of {len(pairs)} days held differ"


def held(path: Path, line: Line, span: str, source: Source) -> bool:
    """The line already holds bars of this span from this source: a second run reads nothing."""
    try:
        return source in bars.sources(path, line, span)
    except LookupError:
        return False  # the store never held a bar of the line's span: the first run


def one(line: Line, old: Path, path: Path, day: date) -> str:
    """A line's old daily rows into the store at path, ready to trade on day, and one line
    saying what came of them; the store's checks may refuse it, and nothing is kept."""
    source, read = form(old)
    try:
        have_days = list(bars.daily(path, line))
    except LookupError:
        have_days = []
    mine = read(line, old)
    if not mine:
        raise ValueError(f"{line.symbol}: the old store holds no daily row of it")
    scaled = _scaled(line, mine, have_days)
    ready = day if have_days else scaled[-1].day + timedelta(1)
    kept, _, parked = store.judge(line, have_days, ready, shelf=scaled)
    if parked:
        raise ValueError(f"{line.symbol}: the one store would park it: {parked.reason}")
    have = {bar.day for bar in have_days}
    with bars.writing(path, source) as round_:
        filled = round_.days(line, [bar for bar in kept if bar.day not in have])
    return f"{line.symbol}: {filled} days filled from {kept[0].day}; {_differ(scaled, have_days)}"


def _pending(path: Path, lines: list[Line]) -> list[Line]:
    """The research lines not yet taken that still hold old-desk days."""
    note = path.parent / ROWS_TAKEN
    held = note.read_text() if note.is_file() else ""  # bounded: one line a symbol
    done = set(held.splitlines())
    return [
        line
        for line in lines
        if line not in LINES
        and f"{line.venue} {line.symbol}" not in done
        and backfill.old_days(path, line)
    ]


def _false_open(path: Path, line: Line) -> bool:
    """An old day of the line opens, against its close, further from its dividend-adjusted twin's
    open than the board allows; a line with no twin held cannot be told and keeps its turn."""
    try:
        twin = {b.day: b for b in bars.daily(path, replace(line, symbol=line.symbol + TAG))}
    except LookupError:
        return False
    old = backfill.old_days(path, line)
    return any(
        abs(t.open * b.close - t.close * b.open) > OPENS_AGREE * t.close * b.open
        for b in bars.daily(path, line)
        if b.day in old and (t := twin.get(b.day))
    )


def _half_replaced(path: Path, line: Line) -> bool:
    """An old row and an archive row within BESIDE days, next held days, over a quarter apart."""
    kinds = bars.by_day(path, line)
    closes = {bar.day: bar.close for bar in bars.daily(path, line)}
    days = sorted(kinds)
    return any(
        (kinds[a] in backfill.OLD_KINDS) != (kinds[b] in backfill.OLD_KINDS)
        and Source.ARCHIVE in (kinds[a], kinds[b])
        and (b - a).days <= BESIDE
        and abs(closes[b] / closes[a] - 1) > QUARTER_APART
        for a, b in zip(days, days[1:], strict=False)
    )


def old_run(
    path: Path, lines: list[Line], whole: Callable[[Line], Answer], limit: int
) -> tuple[str, int]:
    """`research`, told whole: what it replaced and named, a FAULT for each line left half
    replaced, and a last line counting the lines still holding old-desk days and those taken.
    Red (1) only for a half-replaced line; a day the archive lacks or a refusal ends green."""
    before = _pending(path, lines)
    answered, named = research(path, lines, whole, limit)
    after = _pending(path, lines)
    faults = [
        f"FAULT: {line.symbol}: an old row stands beside an archive row over a quarter apart"
        for line in before
        if line not in after and _half_replaced(path, line)
    ]
    last = f"{len(after)} lines still hold old-desk days; {len(before) - len(after)} taken this run"
    said = [*answered, *(f"NOT REPLACED: {x}" for x in named), *faults, last]
    return "\n".join(said), int(bool(faults))


def research(
    path: Path, lines: list[Line], whole: Callable[[Line], Answer], limit: int
) -> tuple[list[str], list[str]]:
    """The next `limit` lines of the research list still holding old-desk days, none the desk
    trades, those with a false old open first (`_false_open`), replaced by the archive's as-traded
    days (`backfill.adopt`). Each line taken is
    written to ROWS_TAKEN beside the store, a refused one too: a run goes on where one ended."""
    note = path.parent / ROWS_TAKEN
    todo = sorted(_pending(path, lines), key=lambda x: not _false_open(path, x))[:limit]
    answered = backfill.adopt(path, todo, whole, limit)
    with note.open("a") as kept:
        kept.writelines(f"{line.venue} {line.symbol}\n" for line in todo)
    return answered


class Plan(NamedTuple):
    """One named fund's old days against the archive's: replaced, withdrawn, and the two kinds
    of day that stand (one judged by its nearest old day, one with no old day the archive gives)."""

    line: Line
    replace: list[Bar]
    withdraw: list[date]
    stands: list[date]
    untold: list[date]


def _old_bars(path: Path, line: Line) -> dict[date, Bar]:
    """The old-desk days a line still reads, with their prices: a withdrawn day is not read."""
    try:
        live = {bar.day: bar for bar in bars.daily(path, line)}
    except (LookupError, FileNotFoundError):  # a line never written holds no old row
        return {}
    old = backfill.old_days(path, line)
    return {day: bar for day, bar in live.items() if day in old}


def _apart(old: Bar, given: Bar) -> bool:
    """Any of the old day's four prices further from the archive's than the store lets two agree."""
    pairs = zip(_prices(old), _prices(given), strict=True)
    return any(abs(x - y) > bars.AGREE * y for x, y in pairs)


def _plan(path: Path, line: Line, today: date) -> Plan:
    """A named fund's plan, the archive asked once from its first old day; nothing is written."""
    old = _old_bars(path, line)
    if not old:
        return Plan(line, [], [], [], [])
    given = {bar.day: bar for bar in archive.fetch(line, today + timedelta(1), since=min(old))}
    agreed = sorted(day for day in old if day in given)
    withdraw: list[date] = []
    stands: list[date] = []
    untold: list[date] = []
    for day in sorted(day for day in old if day not in given):
        if not agreed:
            untold.append(day)
            continue
        near = min(agreed, key=lambda other: abs((other - day).days))
        (withdraw if _apart(old[near], given[near]) else stands).append(day)
    return Plan(line, [given[day] for day in agreed], withdraw, stands, untold)


def _said(plan: Plan, write: bool) -> list[str]:
    """The line a named fund's plan is told as, and a line for each day that stands."""
    symbol = plan.line.symbol
    words = "replaced {}, withdrew {}" if write else "would replace {}, would withdraw {}"
    head = f"{symbol}: " + words.format(len(plan.replace), len(plan.withdraw))
    if plan.withdraw:
        head += ": " + " ".join(day.isoformat() for day in plan.withdraw)
    return [
        head,
        *(f"{symbol}: {day} stands, its nearest old day agrees" for day in plan.stands),
        *(f"{symbol}: {day} could not be told, no comparable old day" for day in plan.untold),
    ]


def named(path: Path, names: list[str], write: bool, today: date) -> list[str]:
    """The named funds told, and with write replaced: every answer is in hand before the first
    write, so a refused one or an unknown name writes nothing and raises."""
    if not names:
        raise ValueError("old: no fund named")
    by_name = {line.symbol: line for line in order()}
    unknown = [name for name in names if name not in by_name]
    if unknown:
        raise ValueError(f"old: no fund named {' '.join(unknown)}")
    plans = [_plan(path, by_name[name], today) for name in names]
    if write:
        with bars.writing(path, Source.ARCHIVE) as opened:
            for plan in plans:
                if plan.replace or plan.withdraw:
                    opened.daily(plan.line, plan.replace, withdrawn=plan.withdraw)
    return [line for plan in plans for line in _said(plan, write)]


def main(old: Path, path: Path, lines: list[Line], doing: Callable[[Line, Path, Path], str]) -> str:
    """Every line's old bars in turn by `doing`, each its own round; one refused is said and the
    rest go on. Every line's fate is written as it is known, and all of it is returned."""
    said = []
    for line in lines:
        try:
            said.append(doing(line, old, path))
        except (ValueError, LookupError, sqlite3.Error) as reason:
            said.append(f"{line.symbol}: refused: {reason}")
        sys.stdout.write(said[-1] + "\n")
    return "\n".join(said)


def gaps(home: Path, register: Path, now: datetime) -> int:
    """THE NIGHTLY GAP FILL: desk/quality.py's job over the database in home, a day the broker
    lacks taken from the register's stooq_store before the archive; its one line and exit code."""
    return quality.run(home, now, local(register, home / keeper.HOT))


if __name__ == "__main__":
    DATA = Path(os.environ.get("KESTREL2_DATA") or sys.exit("headstart_days: no KESTREL2_DATA"))
    REGISTER = DATA.parent / "kestrel2_notes" / "data_register.md"
    TODAY = datetime.now(UTC).date()
    try:
        WORDS = sys.argv[2:]
        if sys.argv[1:2] == ["old"] and WORDS and not WORDS[0].isdigit():
            WRITING = WORDS[-1] == WRITE
            NAMED = named(DATA / bars.LIVE, WORDS[:-1] if WRITING else WORDS, WRITING, TODAY)
            sys.stdout.write("\n".join(NAMED) + "\n")
            sys.exit(0)
        if sys.argv[1:2] == ["old"]:
            ASKED = partial(backfill.archive_whole, today=datetime.now(UTC).date())
            LIMIT = int(sys.argv[2]) if sys.argv[2:] else backfill.LINES_A_RUN
            SAID, CODE = old_run(DATA / bars.LIVE, order(), ASKED, LIMIT)
            sys.stdout.write(SAID + "\n")
            sys.exit(CODE)
        if sys.argv[1:] == ["gaps"]:
            sys.exit(gaps(DATA, REGISTER, datetime.now(UTC)))
        FOUND = headstart.imports(REGISTER)
        OLDS = [p for p in FOUND if p.suffix == ".db" or _daily(p)]
        OLDS or sys.exit("headstart_days: the register tags no daily store IMPORT")
        for OLD in sorted(OLDS, key=lambda p: p.suffix != ".db"):  # the database first
            main(OLD, DATA / bars.LIVE, order(), partial(one, day=datetime.now(UTC).date()))
    except (OSError, ValueError, sqlite3.Error, bars.NoRound, HTTPException) as reason:
        sys.exit(f"headstart_days: {type(reason).__name__}: {reason}")
