"""quality - THE DATA QUALITY MONITOR (R-RUNNER-217, his ruling of 16 November 2026), first steps:
the daily timeframe, then the rollups. Every line's daily bars are audited against its venue's
calendar (a session with no bar is a gap; a fault is whatever the store's own checks find), each
gap is backfilled by desk/backfill.py (the broker, local Stooq when handed, then the archive), the
line is audited again, and one line is printed: green, or what stays red and why. The coarser
timeframes the store can build (1h, 4h, 1wk) are rolled up from the finer bars it holds, and a
built bar that differs from a pulled one is a red fault. Exit 0 only when green."""

from __future__ import annotations

import json
import os
import shutil
import sys
import time as clocks
from bisect import bisect_left
from collections.abc import Callable, Container, Iterable, Iterator, Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import NamedTuple, TypeVar, cast

from desk import (
    archive,
    backfill,
    bars,
    command,
    coverage,
    gateway,
    history,
    history_write,
    keeper,
    quality_listed,
    quality_rolloff,
    venues,
)
from desk.bars import Source
from desk.bars_read import one_pass
from desk.gateway import Known
from desk.lines import LINES, POLLED_LINES, TRADED, Line
from desk.quality_due import due, last_session
from desk.quality_kinds import GOLDEN, TREAT, Emptied, Finding, Kind, silent_lines, silent_words
from desk.quality_kinds import emptied as emptied
from desk.quality_kinds import kind as kind
from desk.spans import EPOCH, FIVE, SPANS, Five, Timed
from desk.store import AGREE, ASTRAY, Answer, Bar, Refused
from desk.store import _clean as cleaned

_T = TypeVar("_T")
MONITOR_SECONDS = 1500.0  #: the quality run's whole length: inside the greenkeeper's pass limit
#: the only modules that read the score (DQ-07): per line, never a size, a gate or a halt
READERS = ("desk/store_fill.py", "desk/store_scope.py", "lab/headstart_days.py", "lab/store_hot.py")


def _missing(line: Line, held: tuple[Bar, ...], today: date) -> list[date]:
    """The holes from the first held bar to yesterday."""
    days = {bar.day for bar in held}
    return line.holes(days, min(days, default=today), today - timedelta(1))


def _through(line: Line, now: datetime) -> date:
    """The day before which the store's checks hold sessions closed: today once the venue's
    session of today has closed (its auction ended) by now, else the day after it is excluded."""
    today = now.date()
    traded = venues.sessions(line.venue, today, today) == (today,)
    return (
        today + timedelta(1) if traded and venues.hours(line.venue, today).auction <= now else today
    )


Answered = Container[tuple[str, date]]  #: (symbol, day) holes every source answered empty


def audit(path: Path, line: Line, now: datetime, answered: Answered = frozenset()) -> list[str]:
    """What is red about one line's daily bars as of now: its gaps (but those every source
    answered empty), then each un-noted fault the store's checks find on a day that is not
    itself a gap. A session closed by now counts."""
    today, held = now.date(), backfill._held(path, line)
    if not held:
        return [f"{line.symbol}: holds no daily bar"]
    gaps = _missing(line, held, today)
    found = [
        f
        for f in cleaned(line, held, _through(line, now), today)[1]
        if not f.noted and f.day not in gaps
    ]
    open_ = [day for day in gaps if (line.symbol, day) not in answered]
    red = [f"{line.symbol}: {len(open_)} sessions missing, the first {open_[0]}"] if open_ else []
    return red + [f"{line.symbol}: {f.what}" for f in found]


def gaps(
    path: Path, lines: Iterable[Line], today: date, answered: Answered = frozenset()
) -> list[tuple[Line, date]]:
    """Every gap of every line, for the filler, but those every source answered empty."""
    return [
        (line, day)
        for line in lines
        for day in _missing(line, backfill._held(path, line), today)
        if (line.symbol, day) not in answered
    ]


def named(path: Path, lines: Iterable[Line], today: date, kept: dict[tuple[str, date], str]) -> str:
    """The holes still missing that every source answered empty, a line's once: how many, the
    first, and when and of which sources it was asked; never red (O231 (4))."""
    held = [(line, gaps(path, [line], today)) for line in lines]
    found = [(line, [day for _, day in got if (line.symbol, day) in kept]) for line, got in held]
    said = [
        f"{line.symbol} {len(days)} sessions, the first {days[0]}, {kept[(line.symbol, days[0])]}"
        for line, days in found
        if days
    ]
    return f"; answered empty: {'; '.join(said)}" if said else ""


NONE_HELD = (  #: `bars.rolled_day`'s words for holding no five-minute bar; reworded, they stay red
    Refused("no five-minute bar was ever kept for the line"),
    Refused("no five-minute bar held for the day"),
)


def _built(path: Path, line: Line, day: date) -> Answer:
    """The day's bar built from the five-minute bars held for it: holding none is an empty
    answer of the rollup, as an archive's with no bar is; any other refusal stays a refusal."""
    got = bars.rolled_day(path, line, day)
    return () if got in NONE_HELD else got


def rolled(path: Path, line: Line, today: date) -> tuple[int, list[str]]:
    """The line's coarser bars built from its finer ones, and how many landed, with the faults
    where a built bar differs from one held. A line holding no finer bars has nothing to build."""
    now = datetime.combine(today, time(), UTC)
    return history_write.roll(path, line, now), history_write.clashes(path, line, now)


#: the intraday timeframes audited for thin sessions
SHORT = ("1m", "2m", FIVE, "10m", "15m", "30m", "1h", "4h")


def _starts(path: Path, line: Line, span: str, until: datetime) -> list[datetime]:
    """When the line's bars of one short span start, as held in either database (the short one,
    or the long one read as its own); a span never held has none."""
    found: list[datetime] = []
    for home in (path, path.with_name(bars.HISTORY)):
        if not home.is_file():
            continue
        try:
            if span == FIVE:
                found += [b.start for b in bars.five(home, line, EPOCH, until)]
            else:
                found += [b.start for b in bars.timed(home, line, span, EPOCH, until)]
        except LookupError:  # this database never held the span for the line: nothing to add
            continue
    return found


def thin(path: Path, line: Line, today: date) -> list[str]:
    """For each short timeframe, the sessions between the first and the last bar held on which
    the line holds none, each named red; where a finer span holds bars on all of them the
    line says it is rollable from that span, else that no source holds them yet."""
    until, red = datetime.combine(today, time(), UTC), []
    finer: dict[str, set[date]] = {}
    for span in SHORT:
        days = {start.date() for start in _starts(path, line, span, until)}
        held = venues.sessions(line.venue, min(days), max(days)) if days else ()
        short = [d for d in held if d not in days]
        if short:
            base = next((f for f, held in finer.items() if set(short) <= held), None)
            how = f", rollable from {base}" if base else ", no source holds them yet"
            first = f"{len(short)} sessions with no {span} bar, the first {short[0]}"
            red.append(f"{line.symbol}: {first}{how}")
        if days:
            finer[span] = days
    return red


VOLUME_TOLERANCE = 0.5  #: a day's five-minute volume may exceed the daily bar's by this share


def volumes(path: Path, line: Line, today: date) -> list[str]:
    """The days on which the summed five-minute volume exceeds the daily bar's by more than the
    tolerance (a second feed counted twice). Five-minute bars short of the daily volume are a
    thin session, not a volume fault."""
    total: dict[date, int] = {}
    try:
        fives = bars.five(path, line, EPOCH, datetime.combine(today, time(), UTC))
    except LookupError:  # the store never held five-minute bars for the line: nothing to sum
        return []
    for five in fives:
        total[five.start.date()] = total.get(five.start.date(), 0) + five.volume
    daily = {held.day: held.volume for held in backfill._held(path, line)}
    off = sorted(
        d for d, v in total.items() if d in daily and v > daily[d] * (1 + VOLUME_TOLERANCE)
    )
    said = f"{line.symbol}: {len(off)} days with five-minute volume over the daily"
    return [f"{said}, first {off[0]}"] if off else []


BASIS = {  #: sources whose prices are one adjustment basis; any other source is its own
    bars.Source.IBKR: "IBKR",
    bars.Source.IBKR_DAILY: "IBKR",
    bars.Source.BACKFILL: "archive",
    bars.Source.ARCHIVE: "archive",
}


def basis(path: Path, line: Line) -> list[str]:
    """Red when the line's daily series is kept from more than one adjustment basis (a rule
    reading across a basis change sees a false jump); the bases are named, IBKR's first."""
    try:
        held = bars.sources(path, line, bars.DAILY)
    except LookupError:  # the store never held this line's daily bars: no basis to mix
        return []
    named = {BASIS.get(source, source.value) for source in held}
    mixed = f"{line.symbol}: daily series mixes bases: {', '.join(sorted(named))}"
    return [mixed] if len(named) > 1 else []


def covered(path: Path, lines: list[Line], now: datetime) -> tuple[str, bool]:
    """The desk's coverage score said in words, and whether the parked share is within its cap."""
    held = {}
    for line in lines:
        try:
            held[line.symbol] = len(bars.daily(path, line))
        except LookupError:  # the store never held this line's daily bars: no sessions
            held[line.symbol] = 0
    parked = keeper.parked_live(path, lines, now)
    score = coverage.desk_score(coverage.measure(held, parked))
    return f"coverage {score:.2f}", coverage.parked_within_cap(held, parked)


FREE_FLOOR = 0.10  # the share of its drive the store's folder must leave free (OPS-07)


def disk(home: Path) -> list[str]:
    """Red when the drive holding the store has less than FREE_FLOOR of itself free."""
    usage = shutil.disk_usage(home)
    share = usage.free / usage.total
    low = f"disk: {share:.0%} free on the drive of {home.name}, floor {FREE_FLOOR:.0%}"
    return [low] if share < FREE_FLOOR else []


#: a source's bars of one line's span
Pull = Callable[[Line, str], Sequence[Timed | Five] | Refused]
Pulls = Sequence[tuple[Source, Pull]]  #: the sources in the order they are tried


def _pulled(line: Line, span: str) -> bool:
    """Whether a pull may fill the span: not daily (`gaps`), not a span the venue never supplies,
    not a US hour (the archive's starts at :30; `rolled` builds it from five-minute bars)."""
    return (
        span != "daily"
        and span not in OFFERED.get(line.symbol, ())
        and (line.venue, span) != ("US", "1h")
    )


def _wants(why: Finding | None) -> bool:
    """Whether a cell asks a pull: a gap, a stale span, or bars a venue's feed outage left out of
    its last session; any other hole or a fault is not a pull's."""
    return why is not None and TREAT[why.kind].asked


def _write(path: Path, source: Source, line: Line, span: str, got: Sequence[Timed | Five]) -> None:
    """A pull's bars of one span written through the one writer under their source."""
    with bars.writing(path, source) as opened:
        if span == "5m":
            opened.five(
                line, [Five(t.start, t.open, t.high, t.low, t.close, t.volume) for t in got]
            )
        else:
            opened.timed(line, span, cast(Sequence[Timed], got))  # only 5m comes as Five


def fill_cells(path: Path, lines: Iterable[Line], pulls: Pulls, now: datetime) -> list[str]:
    """Each intraday cell holding no bar or held but behind (daily gaps have `gaps`) asked of the
    pulls in rank, the broker first then the free archives, each answer written through the one
    writer under its own source until the cell is fresh: a feed that refuses or answers behind is
    replaced by the next. A fresh cell asks nothing; a cell every pull answered empty is kept and
    not asked again that day. What was written."""
    wrote, names = [], [source for source, _ in pulls]
    spent = backfill.cells_empty(path, names, now.date())
    for line in lines:
        for span in HOVER_SPANS:
            skip = (line.symbol, span) in spent or not _pulled(line, span)
            if skip or not _wants(cell(path, line, span, now)):
                continue
            answers = []
            for source, pull in pulls:
                got = pull(line, span)
                answers.append(got)
                if isinstance(got, Refused) or not got:
                    continue
                _write(path, source, line, span, got)
                wrote.append(f"{line.symbol}/{span}: {source.value}")
                if not _wants(cell(path, line, span, now)):
                    break
            due = _due(line, FIVE if span == "5m" else span, now)
            backfill.keep_answers(
                path, line, span, names, answers, now.date(), due, cell(path, line, span, now)
            )
    return wrote


def _before(
    ends: float,
    clock: Callable[[], float],
    cut: list[str],
    step: str,
    items: Iterable[_T],
    symbol: Callable[[_T], str],
) -> Iterator[_T]:
    """The items a step may begin, each tested against the deadline as it is taken; the first
    step cut names the symbols it did not reach."""
    left = list(items)
    for n, item in enumerate(left):
        if clock() >= ends:
            if not cut:
                cut.append(f"{step}: {', '.join(dict.fromkeys(symbol(x) for x in left[n:]))}")
            return
        yield item


def monitor(
    path: Path,
    lines: Iterable[Line],
    broker: backfill.Ask,
    archived: backfill.Ask,
    now: datetime,
    pulls: Pulls = (),
    local: backfill.Ask | None = None,
    limit: float = MONITOR_SECONDS,
    clock: Callable[[], float] = clocks.monotonic,
) -> Finding:
    """Audit, backfill every gap (local Stooq, when given, after the broker), audit again: the one
    line saying green, or what stays red, ending with the run's own time. The whole run has one
    deadline (pattern 24): past `limit` seconds no line or day begins, and the first step cut
    short is named red with the lines it did not reach."""
    every, today, ends = list(lines), now.date(), clock() + limit
    cut: list[str] = []
    built_by = partial(_built, path)

    def reach(step: str, items: Iterable[_T], symbol: Callable[[_T], str]) -> Iterator[_T]:
        return _before(ends, clock, cut, step, items, symbol)

    def lined(step: str) -> Iterator[Line]:
        return reach(step, every, lambda line: line.symbol)

    fill_cells(path, lined("fill cells"), pulls, now)
    asks: backfill.Asks = (*backfill.ordered(broker, archived, local), (Source.ROLLUP_5M, built_by))
    sources = [source for source, _ in asks]
    asked = gaps(path, lined("gaps"), today, backfill.answered(path, sources, today))
    wanted = reach("backfill", asked, lambda ask: ask[0].symbol)
    wrote, unfilled = backfill.fill(path, wanted, asks, today)
    kept = backfill.answered(path, sources, today)
    built = [rolled(path, line, today) for line in lined("roll up")]
    red = [why for line in lined("audit") for why in audit(path, line, now, kept)]
    red += [why for _, faults in built for why in faults]
    red += [why for line in lined("thin") for why in thin(path, line, today)]
    red += [why for line in lined("volumes") for why in volumes(path, line, today)]
    red += [why for line in lined("basis") for why in basis(path, line)]
    red += [f"past its {limit:.0f} s limit, step not reached: {cut[0]}"] if cut else []
    red += disk(path.parent)
    red += [stale] if (stale := archive.alert(path.parent, now)) else []
    score, within = covered(path, every, now)
    if not within:
        red.append(f"parked lines exceed {coverage.PARKED_CAP:.0%} of the lines")
    said = f"{len(wrote)} bars backfilled, {sum(n for n, _ in built)} rolled up, {score}"
    told = named(path, every, today, kept) + f" at {now:%Y-%m-%dT%H:%MZ}"
    if not red:
        return Finding(f"quality: green, {len(every)} lines, {said}{told}", Kind.FRESH)
    red_said = f"quality: RED, {said}; {'; '.join(red)}; unfilled {backfill.refusals(unfilled)}"
    return Finding(red_said + told, Kind.FAULT)


def register(path: Path, lines: Iterable[Line]) -> tuple[str, list[str]]:
    """The register of sources: each line's newest daily bar and the source that gave it, and
    the lines whose newest bar came from a replacement (not the broker, the price of record)."""
    rows = [(line, bars.newest(path, line, "daily")) for line in lines]
    held = [(line.symbol, got[1]) for line, got in rows if got]
    replaced = [f"{name}: {src.value}" for name, src in held if src is not Source.IBKR]
    counts = {
        src.value: sum(s is src for _, s in held) for src in dict.fromkeys(s for _, s in held)
    }
    return ", ".join(f"{name} {n}" for name, n in sorted(counts.items())), replaced


def registered(home: Path) -> str:
    """The register command's line, over every polled line (traded, watched, studied)."""
    counts, replaced = register(home / keeper.HOT, POLLED_LINES)
    return f"sources: {counts}; replaced: {'; '.join(replaced) or 'none'}"


def against_record(path: Path, line: Line, record: Bar) -> list[str]:
    """Red when the store's close for the broker's bar day differs from the broker's close (the
    price of record) by more than the sources' agreement (store.AGREE),
    or the store holds no bar for that day."""
    held = {bar.day: bar for bar in bars.daily(path, line)}.get(record.day)
    if held is None:
        return [f"{line.symbol}: no daily bar held for {record.day}, the broker has one"]
    if abs(held.close - record.close) <= record.close * AGREE:
        return []
    return [f"{line.symbol} {record.day}: held close {held.close}, broker's {record.close}"]


def check_records(path: Path, lines: Iterable[Line], ask: backfill.Ask, now: datetime) -> list[str]:
    """The daily check: each line's last ended session asked of the broker and judged by
    `against_record`; a refusal is said, never skipped. Empty when every line agrees."""
    red: list[str] = []
    for line in lines:
        day = _last_session(line, now)
        got = ask(line, day)
        if isinstance(got, Sequence) and got:
            red += against_record(path, line, got[-1])
        else:
            red.append(f"{line.symbol} {day}: the broker gave no bar to check against: {got}")
    return red


BROKER_DOWN_HEAD = "data quality "  #: a broker finding opens so; hover and alarm share it
OFFERED = {"VUAG": ("1m", "15m", "30m", "4h")}  #: spans a line's venue never supplies: not a gap
HOVER_SPANS = ("5m", "15m", "30m", "1h", "4h", "daily", "1wk", "1m")  #: every span, as stored
REMIND = timedelta(minutes=30)  #: while red, one reminder this often
_last_session, _due = last_session, due  #: desk.quality_due's, by the names used here


def _held_on(path: Path, line: Line, span: str, day: date) -> set[datetime]:
    """When the line's bars of one short span start on a day, as held; none if never held."""
    since = datetime.combine(day, time(), UTC)
    try:
        got = bars.five if span == FIVE else partial(bars.timed, span=span)
        return {b.start for b in got(path, line, since=since, until=since + timedelta(1))}
    except (LookupError, FileNotFoundError):  # the store never held this span for the line
        return set()


def _outage(path: Path, line: Line, span: str, day: date) -> list[datetime]:
    """The moments of the venue's session `day` on the span's marks at which the line holds no bar
    and neither does any other polled line of its venue, a studied one too: a feed stopped for the
    whole venue, never one line's quiet spell. One line holding the span alone: none."""
    length, hours = timedelta(seconds=SPANS[span].seconds), venues.hours(line.venue, day)
    anchor = EPOCH + timedelta(seconds=SPANS[span].anchor)
    first = anchor + (hours.open - anchor) // length * length
    due = {first + length * n for n in range((hours.close - first) // length + 1)}
    own = _held_on(path, line, span, day)
    gone, seen = {t for t in due if t < hours.close} - own, False
    if not own or not gone:
        return []
    for other in (o for o in POLLED_LINES if o.venue == line.venue and o != line):
        theirs = _held_on(path, other, span, day)
        seen, gone = seen or bool(theirs), gone - theirs
        if not gone:
            return []
    return sorted(gone) if seen else []


def behind(path: Path, line: Line, span: str, now: datetime) -> Finding | None:
    """None when the line's newest bar of one span is of the span's due session; else why: the span
    holds no bar (a gap), or how far behind (stale). It reads and asks nothing more."""
    name = FIVE if span == "5m" else span
    try:
        got = bars.newest(path, line, name)
    except LookupError:  # the store never held this span for the line: a gap, said in words
        got = None
    if got is None:
        return Finding("holds no bar", Kind.GAP)
    due = _due(line, name, now)
    whole = quality_listed.whole_hours(path, line, due) if name in ("1h", "4h") else None
    due = due if whole is None else min(due, whole)  # owed only a session whole hours can make
    at = date.fromordinal(got[0]) if name == "daily" else (EPOCH + timedelta(seconds=got[0])).date()
    if at < due:
        return Finding(f"newest {at}, last session {due}", Kind.STALE, at)
    return None


def _no_trade(path: Path, line: Line, span: str, now: datetime) -> Finding | None:
    """NO TRADE for a stale short-span cell of a line the desk does not trade, when every pull
    source answered the span empty today and another line of its venue holds the due session's
    bar: the line did not trade, the feed did not stop. Else None, and the cell stays stale."""
    name = FIVE if span == "5m" else span
    due = _due(line, name, now)
    if name not in SHORT:
        return None
    if idle := quality_listed.untraded(path, line, due):
        return idle
    if line in TRADED:
        return None
    if not backfill.cell_quiet(path, line.symbol, name, due, now.date()):
        return None
    if not any(
        _held_on(path, o, name, due) for o in POLLED_LINES if o.venue == line.venue and o != line
    ):
        return None
    said = " / ".join(s.value for s in backfill.PULL_SOURCES)
    return Finding(f"no trade on {due}: asked {now.date()} of {said}", Kind.NO_TRADE, due)


def cell(path: Path, line: Line, span: str, now: datetime) -> Finding | None:
    """None when the line's newest bar of one span is of its venue's last ended session (a
    week's: of that week or the one before); else why: `behind`, a feed outage, a day moved off
    IBKR or a golden line's hole."""
    if (short := behind(path, line, span, now)) is not None:
        return _no_trade(path, line, span, now) or short
    name = FIVE if span == "5m" else span
    due = _due(line, name, now)
    if name not in ("daily", "1wk") and (gone := _outage(path, line, name, due)):
        return Finding(
            f"{len(gone)} bars missing in its venue's feed, the first on {due}", Kind.OUTAGE, due
        )
    if name == "daily" and (off := bars.moved_off(path, line)):  # IBKR first (B3)
        return Finding(f"{len(off)} days moved off IBKR, the first {off[0]}", Kind.FAULT, off[0])
    return _hole(path, line, due) if name == "daily" and line.symbol in GOLDEN else None


def _hole(path: Path, line: Line, due: date) -> Finding | None:
    """A golden line's hole inside the history is red too: its missed sessions, or None."""
    hole = _missing(line, backfill._held(path, line), due + timedelta(1))
    if not hole:
        return None
    return Finding(f"{len(hole)} sessions missing, the first {hole[0]}", Kind.HOLE, hole[0])


def escalate(red_kind: str, seen: frozenset[str]) -> str:
    """Which model a red kind wakes, cheapest first: Opus for a kind never seen, Sonnet to fix a
    kind already seen. (Haiku reads the fault and names its kind, `Finding.kind`, before this.)"""
    return "sonnet" if red_kind in seen else "opus"


class Judged(NamedTuple):
    """One cell of the hover: the database it is judged under, its line and span, why not fresh."""

    db: str
    line: Line
    span: str
    why: Finding | None


@one_pass()  # thousands of reads in a row, many the same line, span and day (RB-822)
def judged(paths: dict[str, Path], lines: Iterable[Line], now: datetime) -> list[Judged]:
    """Every line x span the venue supplies, judged once: a span is judged under the first database
    whose path reaches its file (`bars.files`), never again under another that reaches the same."""
    held, seen, out = list(lines), set(), []
    for db, path in paths.items():
        for line in held:
            for span in HOVER_SPANS:
                home = SPANS[FIVE if span == "5m" else span].home
                key = (bars.files(path)[home], line.symbol, span)
                if span in OFFERED.get(line.symbol, ()) or key in seen:
                    continue
                seen.add(key)
                out.append(Judged(db, line, span, cell(path, line, span, now)))
    return out


def _units(db: str, path: Path, lines: list[Line], now: datetime) -> str:
    """One table row: the held daily days the store's checks judge a wrong unit, goal none."""
    odd = []
    for line in lines:
        held = backfill._held(path, line)
        faults = cleaned(line, held, _through(line, now), now.date())[1] if held else []
        odd += [(line.symbol, f.day) for f in faults if ASTRAY in f.what]
    first = f", the first {odd[0][0]} {odd[0][1]}" if odd else ""
    return f"{db} wrong units: {len(odd)}{first}"


def _leaps(db: str, path: Path, lines: list[Line]) -> str:
    """One table row: held days standing over three times or under a third of both neighbours'
    close, where the line records no split on that day; goal none."""
    odd = []
    for line in lines:
        held = sorted(backfill._held(path, line), key=lambda b: b.day)
        split_days = {day for day, _ in line.splits}
        for before, bar, after in zip(held, held[1:], held[2:], strict=False):
            ratios = (bar.close / before.close, bar.close / after.close)
            wild = all(r > 3 for r in ratios) or all(r < Decimal(1) / 3 for r in ratios)
            if wild and bar.day not in split_days:
                odd.append((line.symbol, bar.day))
    first = f", the first {odd[0][0]} {odd[0][1]}" if odd else ""
    return f"{db} moves over three times: {len(odd)}{first}"


def _steps(db: str, path: Path, lines: list[Line]) -> str:
    """One table row: held days whose close is over three times or under a third of the day
    before and stays there (two days together each side), with no split, real move or change of
    quote recorded for the day; goal none."""
    odd = []
    for line in lines:
        held = sorted(backfill._held(path, line), key=lambda b: b.day)
        known = {day for day, _ in [*line.splits, *line.real_moves]} | line.requoted
        for first, was, bar, then in zip(held, held[1:], held[2:], held[3:], strict=False):
            stands = not _apart(first, was) and not _apart(bar, then)
            if stands and _apart(was, bar) and bar.day not in known:
                odd.append((line.symbol, bar.day))
    named = f", the first {odd[0][0]} {odd[0][1]}" if odd else ""
    return f"{db} steps that stay: {len(odd)}{named}"


def _untaken(db: str, path: Path, lines: list[Line]) -> str:
    """One table row: recorded splits whose held close still jumps by the split's own factor,
    within a fifth; a factor near one is not judged, a day's own move looks alike; goal none."""
    odd = []
    for line in lines:
        held = sorted(backfill._held(path, line), key=lambda b: b.day)
        for day, factor in sorted(line.splits):
            at = bisect_left(held, day, key=lambda b: b.day)
            if factor * 4 >= 3 and factor * 3 <= 4 or not 0 < at < len(held):
                continue
            if abs(held[at].close / held[at - 1].close / factor - 1) <= Decimal("0.2"):
                odd.append((line.symbol, day))
    first = f", the first {odd[0][0]} {odd[0][1]}" if odd else ""
    return f"{db} recorded splits not taken: {len(odd)}{first}"


def _apart(was: Bar, now: Bar) -> bool:
    """Whether one close is over three times or under a third of the other."""
    return not Decimal(1) / 3 <= now.close / was.close <= 3


def _red(why: Finding | None) -> bool:
    """Whether a cell counts against fresh: judged, and of a kind the desk does not call green (a
    hour no line of its market traded is green: RB-987)."""
    return why is not None and not TREAT[why.kind].green


def _no_trades(whys: Iterable[Finding | None], joint: str = ", ") -> str:
    """How many cells were counted fresh as no trade, in words, so none is hidden; else nothing."""
    quiet = sum(why is not None and why.kind is Kind.NO_TRADE for why in whys)
    return f"{joint}{quiet} no trade" if quiet else ""


def table(paths: dict[str, Path], lines: Iterable[Line], now: datetime) -> str:
    """The hourly table: per database and span, the share fresh, the faults and the gaps, its golden
    lines (green, or each red cell with why), then its register of sources (each newest daily
    bar's source, lines on a replacement). A span another database already judged shows no row."""
    held = list(lines)
    rows, cells = [], judged(paths, held, now)
    for db, path in paths.items():
        for span in HOVER_SPANS:
            why = [c.why for c in cells if (c.db, c.span) == (db, span)]
            if not why:
                continue
            gap = sum(w is not None and w.kind is Kind.GAP for w in why)
            bad = sum(_red(w) for w in why)
            fresh = 100 * (len(why) - bad) // max(len(why), 1)
            row = f"{db}/{span}: {fresh}% fresh, {bad - gap} faults, {gap} gaps"
            rows.append(row + _no_trades(why))
        red = [
            f"{c.line.symbol}/{c.span} ({c.why})"
            for c in cells
            if c.db == db and _red(c.why) and c.line.symbol in GOLDEN
        ]
        rows.append(f"{db} golden: {', '.join(red) or 'green'}")
        rows.append(_units(db, path, held, now))
        rows.append(_leaps(db, path, held))
        rows.append(_steps(db, path, held))
        rows.append(_untaken(db, path, held))
        counts, replaced = register(path, held)
        rows.append(f"{db} sources: {counts}; replaced: {', '.join(replaced) or 'none'}")
    if paths:
        root = next(iter(paths.values())).parent
        lost = [w.split(":")[0] for w in quality_listed.unlisted(root, tuple(held), now.date())]
        rows.append(f"no kept listing: {len(lost)}" + (f", the first {lost[0]}" if lost else ""))
    return "\n".join(rows)


def databases(home: Path) -> dict[str, Path]:
    """The two databases the monitor watches, by name: the long one and the short one."""
    return {name: home / name for name in (bars.HISTORY, keeper.HOT)}


def silent_since(state: Path, broker: Known, now: datetime) -> datetime | None:
    """When the broker went unreachable, kept in the alarm's state file; None while it is ready."""
    if broker.ready:
        return None
    kept = json.loads(state.read_text("utf-8")) if state.exists() else {}  # bounded: few keys
    held = kept.get("silent")
    return datetime.fromisoformat(held) if held else now


def quiet(said: Finding) -> bool:
    """Whether the finding is UNKNOWN for the Gateway's own nightly restart: never green, yet
    neither a red job nor an alarm, as only a Gateway down outside the restart reads RED."""
    return TREAT[said.kind].quiet


def hover(
    paths: dict[str, Path],
    lines: Iterable[Line],
    now: datetime,
    broker: Known | None = None,
    since: datetime | None = None,
    emptied: Emptied | None = None,
) -> tuple[Finding, bool]:
    """Every database x line x span judged against the venue's last ended session: the one line
    saying the share fresh, faults (held but behind), gaps (no bar), the worst cell, and whether
    green: every golden line fresh at every span its venue supplies. A broker out of reach says RED
    (UNKNOWN inside its restart), a round that kept no line UNKNOWN: never green."""
    if broker is not None and not broker.ready:
        restart = broker.state is gateway.State.RESTARTING
        began, red = f"{since or now:%H:%M}", "UNKNOWN" if restart else "RED"
        said = f"{BROKER_DOWN_HEAD}{red}: broker unreachable since {began}: {broker.words}"
        return Finding(said, Kind.BROKER_RESTART if restart else Kind.BROKER_DOWN), False
    if emptied is not None:
        gone = f"{emptied.venue} round kept no line since {emptied.since.isoformat()}"
        return Finding(f"data quality UNKNOWN: {gone}: {emptied.why}", Kind.EMPTIED), False
    every = judged(paths, lines, now)
    apart = silent_lines(every, lambda line: _last_session(line, now))
    cells = [
        (f"{c.db}/{c.line.symbol}/{c.span}", c.line, c.why)
        for c in every
        if c.line.symbol not in apart
    ]
    bad = [(name, line, why) for name, line, why in cells if why and _red(why)]
    behind = sorted(
        {f"{n.split('/')[0]}/{n.split('/')[-1]}" for n, _, w in bad if w.kind is not Kind.GAP}
    )
    gap = sum(why.kind is Kind.GAP for _, _, why in bad)
    first = next((b for b in bad if b[1].symbol in GOLDEN), bad[0]) if bad else None
    worst = f"{first[0]} ({TREAT[first[2].kind].label}): {first[2]}" if first else "none"
    share = 100 * (len(cells) - len(bad)) // max(len(cells), 1)
    said = f"data quality: {share}% fresh, {len(bad) - gap} faults, {gap} gaps, worst {worst}"
    said += _no_trades([why for _, _, why in cells], "; ")
    said += f"; stale spans {', '.join(behind)}" if behind else ""
    said += silent_words(apart)
    return Finding(said, first[2].kind if first else Kind.FRESH), not any(
        line.symbol in GOLDEN for _, line, _ in bad
    )


def alarm(
    since: datetime | None, sent: datetime | None, green: bool, why: Finding, now: datetime
) -> tuple[datetime | None, datetime | None, str | None]:
    """The alarm that tells only of change, from when red began and when it last spoke: the first
    red names why, a reminder follows every REMIND while red, the first green says how long it was
    red and falls silent. It returns the new (since, sent) and the message to send, if any."""
    if green:
        told = (
            None
            if since is None
            else f"back to green, red for {(now - since) // timedelta(minutes=1)} minutes"
        )
        return None, None, told
    if quiet(why):  # the Gateway's own restart: no red, no word, the run's state kept
        return since, sent, None
    if why.kind is Kind.BROKER_DOWN:  # a line already red says so once
        why = Finding(why.removeprefix(f"{BROKER_DOWN_HEAD}RED: "), why.kind)
    if since is None or sent is None:
        return now, now, f"data quality RED: {why}"
    if now - sent >= REMIND:
        return since, now, f"data quality still RED: {why}"
    return since, sent, None


def announce(said: str, told: str | None) -> str:
    """What `hover` prints: the freshness line, then `SEND: <message>` when the alarm speaks, the
    line the runner's job posts to Telegram."""
    return f"{said}\n" + (f"SEND: {told}\n" if told else "")


def woken(said: Finding, seen: frozenset[str]) -> tuple[str, str]:
    """The kind of the worst red cell in a freshness line and the model it wakes."""
    if said.kind is Kind.FRESH:
        raise ValueError(f"a red freshness line names no worst cell's kind: {said!r}")
    return kind(said), escalate(kind(said), seen)


def watch(
    state: Path, said: Finding, green: bool, now: datetime, silent: datetime | None = None
) -> str | None:
    """One check of the alarm with its state (since, sent, the kinds seen) kept in a file between
    runs, replaced whole; returns the message to send, if any. The first red also names the model
    its worst fault's kind wakes: Opus for a kind never seen, Sonnet for one seen."""
    held = json.loads(state.read_text("utf-8")) if state.exists() else {}  # bounded: few kinds
    since, sent = (
        datetime.fromisoformat(held[k]) if held.get(k) else None for k in ("since", "sent")
    )
    seen = frozenset(held.get("seen", ()))
    first = since is None or sent is None
    since, sent, told = alarm(since, sent, green, said, now)
    if told and not green and first:
        red_kind, model = woken(said, seen)
        told += f" (wakes {model}: {red_kind})"
        seen |= {red_kind}
    temp = state.with_suffix(".tmp")
    temp.write_text(
        json.dumps(
            {
                "since": since and since.isoformat(),
                "sent": sent and sent.isoformat(),
                "seen": sorted(seen),
                "silent": silent and silent.isoformat(),
            }
        ),
        "utf-8",
    )
    temp.replace(state)
    return told


def exit_code(said: Finding) -> int:
    """The job's and the record's exit: 0 only for a kind that is green, whatever its words say."""
    return 0 if TREAT[said.kind].green else 1


def run(home: Path, now: datetime, local: backfill.Ask | None = None) -> int:
    """THE QUALITY JOB over every line of the database in home: the monitor with the broker, the
    archive and (when given) a local daily source; its one line printed, 0 only when green.
    It watches every polled line, a studied one too; only the record run stays on the traded.
    A red record is run again, its red line kept; a green one is not asked."""
    ask = backfill._broker(home, now)
    try:
        command._record(home, dict(command.JOB_RECORDS)["the quality record"])
    except ValueError:
        record_run(home, ask, now)
    said = monitor(
        home / keeper.HOT,
        POLLED_LINES,
        ask,
        backfill._archive,
        now,
        (
            (backfill.PULL_SOURCES[0], history.recent(now, home)),
            (backfill.PULL_SOURCES[1], archive.five_pull(now)),
        ),
        local,
    )
    sys.stdout.write(f"{said}\n")
    return exit_code(said)


def record_run(home: Path, ask: backfill.Ask, now: datetime) -> Finding:
    """The record run: `check_records` over the hot store, its one line (`RED: ` and the reasons
    when red, else `green`, then ` at YYYY-MM-DDTHH:MMZ`, the run's time) appended to the record."""
    red = check_records(home / keeper.HOT, LINES, ask, now)
    said = Finding(
        ("RED: " + "; ".join(red) if red else "green") + f" at {now:%Y-%m-%dT%H:%MZ}",
        Kind.FAULT if red else Kind.FRESH,
    )
    with (home / dict(command.JOB_RECORDS)["the quality record"]).open(
        "a", encoding="utf-8"
    ) as kept:
        kept.write(said + "\n")
    return said


if __name__ == "__main__":
    home, now = Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)
    if sys.argv[1:] == ["table"]:
        sys.stdout.write(table(databases(home), POLLED_LINES, now) + "\n")
        sys.exit(0)
    if sys.argv[1:] == ["hover"]:
        alarmed, broker = home / "hover_alarm.json", gateway.known(now)
        silent = silent_since(alarmed, broker, now)
        found, ok = hover(databases(home), POLLED_LINES, now, broker, silent, emptied(home, now))
        sys.stdout.write(announce(found, watch(alarmed, found, ok, now, silent)))
        sys.exit(0 if ok or quiet(found) else 1)
    if sys.argv[1:] == ["register"]:
        sys.stdout.write(registered(home) + "\n")
        sys.exit(0)
    if sys.argv[1:] == ["record"]:
        said = record_run(home, backfill._broker(home, now), now)
        sys.stdout.write(f"record: {said}\n")
        sys.exit(exit_code(said))
    if sys.argv[1:2] == ["rolloff"]:
        gone, left = quality_rolloff.rolloff(Path(sys.argv[2]), home)
        sys.stdout.write(f"rolloff: {len(gone)} duplicates deleted; for his yes: {left}\n")
        sys.exit(0)
    if sys.argv[1:2] == ["rolloff-rows"]:
        sys.stdout.write(
            f"rolloff-rows: {quality_rolloff.write_rolloff_rows(Path(sys.argv[2]), home, LINES)}\n"
        )
        sys.exit(0)
    sys.exit(run(home, now))
