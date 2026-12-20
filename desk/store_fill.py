"""store_fill - EVERY HELD LINE'S STALE SPANS ASKED FOR IN TURN, traded lines first (RB-190; his
13 Dec "green for all tickers"): after the greenkeeper's own red cells each line behind its last
session is asked of the broker in timed batches; each answer is written as it comes, never over a
moment held, and what is refused or left empty is kept with why."""

from __future__ import annotations

import json
import sqlite3
import time as clocks
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import closing, suppress
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from desk import archive, backfill, bars, history_write, listing, quality, venues
from desk.history import Got
from desk.lines import Line
from desk.spans import DAILY, EPOCH, FIVE, SPANS, Timed
from desk.store import STRETCH, Refused

SEEN = ("1m", "2m", FIVE, "10m", "15m", "30m", "1h", "4h", "1wk", DAILY)
_ROWS = "with_bars empty refused silent bars archived unvouched rolled slowest_page slowest_roll"
ROW_KEYS = _ROWS.split()
FULL_SECONDS, GENTLE_SECONDS, GENTLE_MOST = 20 * 60, 5 * 60, 5  #: a batch's time; small: asks open
PAGES_PER_MINUTE = 60  #: answered with every ask open: 52 to 83, measured 9 to 13 Dec
SLOW, QUIET_DAYS, SLACK = 2.0, 7, 120  #: seconds a write may hold the writer; days a line rests
FILL_ROOT = "store-fill"  #: under the desk's root: one folder of kept listings for each venue
NONE_GIVEN = "the broker answered with no bar"
DEEPS = {"1m": 30, "2m": 60, "5m": 60, "10m": 60, "15m": 60}  #: days back the source holds
UNVOUCHED = "outside their day's daily bar as held, or a day with none"
Key = tuple[str, str]  #: a line's venue and symbol
Seen = dict[Key, dict[str, tuple[date, bool]]]  #: by line, then span: newest day, fresh
Keep = Callable[[Line, str, Sequence[Any]], int]
Page = Any  #: the asker's page: .cell (with .line and .span), .frame, .since, .until


class Want(NamedTuple):
    """A frame the store owes a line, asked from `since`."""

    line: Line
    frame: str  #: 'roll' asks nothing: it builds the 1h, 4h and weeklies
    since: date | None  #: the first day to ask


@dataclass(frozen=True)
class Given:
    """What a batch is handed: the lines, the asker, the listing reader, the notes, the clock."""

    known: Mapping[Key, Line]
    tiers: Sequence[Collection[Key]]  #: in order; the first is the lines the desk trades
    plan: Callable[[Sequence[Want], datetime], list[Page]]  #: the asker's pages for wants
    fetch: Callable[[list[Page], Callable[[Page, Got], None], int, Callable[[], bool]], object]
    most: int  #: asks the asker keeps open at full size
    read: Callable[[Path, datetime, Sequence[Line]], Mapping[str, Any]]
    record: Callable[[dict[str, Any]], None]
    notes: Path
    archive: Callable[[Line, str], Sequence[Timed] | Refused]  #: the free archive's short bars
    tick: Callable[[], float] = clocks.monotonic


def _rows(home: Path) -> Iterator[Any]:
    """Each held span's (venue, symbol, span, newest, oldest moment), from both databases."""
    sql = (
        "SELECT venue, symbol, span, (SELECT max(at) FROM bar WHERE venue = h.venue AND symbol = "
        "h.symbol AND span = h.span) n, (SELECT min(at) FROM bar WHERE venue = h.venue AND symbol "
        "= h.symbol AND span = h.span) FROM held h WHERE n NOT NULL AND "
        "span IN ('1m','2m','five-minute','10m','15m','30m','1h','4h','1wk','daily')"
    )
    for uri in ((home / name).as_uri() for name in (bars.LIVE, bars.HISTORY)):
        with closing(sqlite3.connect(f"{uri}?mode=ro", uri=True, timeout=bars.WAIT)) as db:
            yield from db.execute(sql).fetchall()


def scan(home: Path, due: Mapping[str, date]) -> Seen:
    """Each held span's (newest day in either database, fresh); a row with no bar is none held."""
    seen: Seen = {}
    for venue, symbol, span, at, _ in sorted(r for r in _rows(home) if r[0] in due):  # in order
        day = date.fromordinal(at) if span == DAILY else (EPOCH + timedelta(seconds=at)).date()
        # a weekly as desk.quality judges it: a week's grace from its Monday
        fresh = due[venue] - timedelta(due[venue].weekday() + 7 if span == "1wk" else 0)
        seen.setdefault((venue, symbol), {})[span] = day, day >= fresh
    return seen


def firsts(home: Path) -> dict[Key, dict[str, date]]:
    """Each line's first held day, in either database, of every frame in DEEPS."""
    held: dict[Key, dict[str, date]] = {}
    for venue, symbol, span, _, at in _rows(home):
        if (frame := "5m" if span == FIVE else span) in DEEPS:
            day, line = (EPOCH + timedelta(seconds=at)).date(), held.setdefault((venue, symbol), {})
            line[frame] = min(day, line.get(frame, day))
    return held


def since_depth(oldest: Mapping[str, date], today: date) -> dict[str, date]:
    """Each frame whose first held day is later than its source's furthest day: that day."""
    return {f: d for f, n in DEEPS.items() if oldest.get(f, date.min) > (d := today - timedelta(n))}


def _owes(got: Mapping[str, tuple[date, bool]]) -> list[tuple[int, date, str, date | None]]:
    """One line's owed frames, (kind, day, frame, first day): 1h is built from 30m, so it asks
    30m (or rolls, when 30m is fresh); 4h joins it; 15m is asked; weeklies roll from dailies."""
    stale = {span for span, (_, fresh) in got.items() if not fresh}
    near = [got[s][0] for s in ("1h", "4h", "30m") if s in stale]
    out: list[tuple[int, date, str, date | None]] = []
    if near:
        frame = "30m" if "30m" in stale or "30m" not in got else "roll"
        out.append((0 if "1h" in stale else 1, min(near), frame, min(near)))
    out += [(2 if s == "15m" else 3, got[s][0], s, got[s][0]) for s in ("15m", FIVE) if s in stale]
    if fine := [got[s][0] for s in ("1m", "2m", "10m") if s in stale]:  # 2m, 10m roll from 1m
        frame = "1m" if "1m" in stale or "1m" not in got else "roll"
        out.append((3, min(fine), frame, min(fine)))
    day, week = got.get(DAILY), got.get("1wk")
    if day and (not week or (day[0] - week[0]).days >= 11):  # the next week's Friday is held
        out.append((1, date.max, "roll", week[0] if week else None))
    return out


def reach(got: Mapping[str, tuple[date, bool]], due: date) -> date:
    """The last day a line's short bars can enter: its last held daily bar's, which vouches for
    them, or the venue's last ended session if that is older. A day asked for before its daily is
    held is answered and left out, and was not asked again (3,500 lines, the night of 14 Dec)."""
    return min(due, got[DAILY][0]) if DAILY in got else due


def owed(
    seen: Seen,
    due: Mapping[str, date],
    given: Given,
    notes: Mapping[str, Any],
    today: date,
    first: Mapping[Key, Mapping[str, date]],
) -> list[Want]:
    """What the store owes, by tier, _owes' kind, then the least behind: most lines a page."""
    out, quiet, cut = [], notes["quiet"], (today - timedelta(QUIET_DAYS)).isoformat()
    for key, got in seen.items():
        tier = next((n for n, t in enumerate(given.tiers) if key in t), len(given.tiers))
        last = reach(got, due[key[0]])
        name, held = "/".join(key), first.get(key, {})
        deep = {
            frame: far
            for f, far in since_depth(held, today).items()
            if venues.sessions(key[0], far, held[f] - timedelta(1))  # a session lies between
            and notes["deep"].get(f"{name}/{(frame := FIVE if f == '5m' else f)}", "") <= cut
        }
        behind = _owes(got)
        behind += [(4, got[f][0], f, got[f][0]) for f in deep if f not in {o[2] for o in behind}]
        for kind, day, frame, since in behind if key in given.known else ():
            rest = any(quiet.get(k, {"on": ""})["on"] > cut for k in (name, f"{name}/{frame}"))
            asked = notes["asked"].get(f"{name}/{frame}") == f"to {last}"
            if not rest and not asked and (frame in deep or frame == "roll" or day < last):
                want = Want(given.known[key], frame, deep.get(frame, since))
                out.append(((tier, kind, -day.toordinal(), key[1]), want))
    return [want for _, want in sorted(out, key=lambda x: x[0])]


def dailies(
    home: Path,
    seen: Seen,
    due: Mapping[str, date],
    given: Given,
    notes: dict[str, Any],
    now: datetime,
    until: float,
) -> int:
    """Missing daily bars, by the one filler: traded lines first, then those not walked today."""
    kept, today = notes["daily"], now.date().isoformat()

    def turn(key: Key) -> tuple[bool, bool]:
        walked = kept.get("/".join((*key, DAILY)), {}).get("on") == today
        return not any(key in t for t in given.tiers[:1]), walked

    behind = [
        (given.known[k], seen[k][DAILY][0], due[k[0]])
        for k in sorted(seen, key=turn)
        if k in given.known and DAILY in seen[k]
    ]
    landed, said = backfill.bring(home, behind, kept, now, lambda: given.tick() > until)
    for name, why in said.items():
        _note(notes, "refused", name, why, now)
    return landed


def gentle(now: datetime, simcity: bool) -> str | None:
    """Why a batch is small: a trading day's 08:00-21:00 UK, or SimCity at work; else None."""
    at, day = venues.uk_time(now), venues.uk_time(now).date()
    busy = 8 <= at.hour < 21 and any(venues.sessions(v, day, day) for v in ("LSE", "US"))
    return "a trading day's hours" if busy else "SimCity runs" if simcity else None


def say(seen: Seen, given: Given, left: int) -> str:
    """The two figures in words: our lines, and the store span by span; what is left; and the known
    lines holding no bar at all, named, so the fresh figure is never called whole beside them."""
    trade = given.tiers[0]
    never = sorted(f"{v}/{s}" for v, s in given.known if (v, s) not in seen)
    own = [f for k, got in seen.items() if k in trade for _, f in got.values()]
    by = {sp: [got[sp][1] for got in seen.values() if sp in got] for sp in SEEN}
    store = ", ".join(f"{sp} {sum(f)} of {len(f)}" for sp, f in by.items())
    ours = f"{sum(own)} of {len(own)} of their spans fresh; whole store, fresh of held: {store}"
    held = f"; NOT WHOLE: {len(never)} known lines hold no bar at all: {', '.join(never)}"
    return f"; lines we trade: {ours}{held if never else ''}; store work left: {left or 'none'}"


def chosen(todo: Sequence[Want], pages: Callable[[Want], int], size: int) -> list[Want]:
    """The first wants whose pages fit, one venue a symbol; a first one over the size, alone."""
    taken: list[Want] = []
    total, owner = 0, dict[str, Line]()
    for want in todo:
        if owner.setdefault(want.line.symbol, want.line) == want.line:
            total += pages(want)
            if taken and total > size:
                break
            taken.append(want)
    return taken


def _note(notes: dict[str, Any], kind: str, name: str, why: str, now: datetime) -> None:
    notes[kind][name] = {"why": why, "on": now.date().isoformat()}


def _said(
    given: Given, home: Path, now: datetime, wants: Sequence[Want], notes: dict[str, Any]
) -> dict[str, int]:
    """The broker's units by symbol, each venue's lines read under that venue's own root."""
    units = {}
    for venue in sorted({w.line.venue for w in wants}):
        mine = list(dict.fromkeys(w.line for w in wants if w.line.venue == venue))
        for symbol, said in given.read(home / FILL_ROOT / venue.lower(), now, mine).items():
            if isinstance(said, listing.Unlisted):
                _note(notes, "quiet", f"{venue}/{symbol}", f"no unit: {said.reason}", now)
            else:
                units[symbol] = said.magnifier
    return units


@dataclass
class Batch:
    """One batch's work: each answer counted and written, then the rolls."""

    given: Given
    home: Path
    now: datetime
    notes: dict[str, dict[str, Any]]
    row: dict[str, Any]
    units: Mapping[str, int]
    last: Mapping[Key, date]  #: each line's `reach`
    until: float  #: the clock's reading when the batch's time is out
    sent: Counter[Any] = field(default_factory=Counter)  #: pages planned, by cell
    ended: list[str] = field(default_factory=list)
    wrote: set[Line] = field(default_factory=set)
    spared: bool = False  #: the archive turned an ask away: it is asked no more this batch
    archived: set[tuple[Line, str]] = field(default_factory=set)  #: asked of the archive
    cells: dict[Any, dict[str, Any]] = field(default_factory=dict)

    def late(self) -> bool:
        """The batch has ended (a slow write) or is out of its time."""
        return bool(self.ended) or self.given.tick() > self.until

    def took(self, key: str, began: float, what: str) -> float:
        """What a write took, kept as its kind's slowest; too long ends the batch."""
        took = self.given.tick() - began
        self.row[key] = max(self.row[key], took)
        if took > SLOW:
            self.ended.append(f"{what} held the writer {took:.1f} s")
        return took

    def held(self, line: Line, frame: str, days: tuple[date, date]) -> set[datetime]:
        """The days' moments held in either database: the writer replaces one of any source."""
        since, until = (datetime.combine(d, time(), UTC) for d in days)
        found: set[datetime] = set()
        for path in (self.home / bars.LIVE, self.home / bars.HISTORY):
            with suppress(LookupError, FileNotFoundError):  # never held there: no moment held
                read = (  # five minutes has its own reader
                    bars.five(path, line, since, until) if frame == FIVE
                    else bars.timed(path, line, frame, since, until)
                )  # fmt: skip
                found |= {b.start for b in read}
        return found

    def vouched(self, page: Page, got: Sequence[Any], unit: int) -> list[Any]:
        """The bars their day's held daily bar holds: no split since, no wrong unit, gets in."""
        line, kept = page.cell.line, dict[date, Any]()
        with suppress(LookupError, FileNotFoundError):  # no daily held: none vouched for
            kept = {d.day: d for d in bars.daily(self.home / bars.LIVE, line, since=page.since)}
        reach = {d: (b.low * (1 - STRETCH), b.high * (1 + STRETCH)) for d, b in kept.items()}
        own = [(b, b.low / unit, b.high / unit, reach.get(b.start.date())) for b in got]
        return [b for b, low, high, day in own if day and day[0] <= low and high <= day[1]]

    def put(
        self,
        page: Page,
        got: Sequence[Any],
        unit: int,
        keep: Keep,
        days: tuple[date, date],
        count: str,
    ) -> None:
        """Write a page's bars that have ended, are vouched for and neither database holds."""
        line, frame = page.cell.line, FIVE if page.frame == "5m" else page.frame
        held, length = self.held(line, frame, days), timedelta(seconds=SPANS[frame].seconds)
        new = [b for b in got if b.start + length <= self.now and b.start not in held]
        fresh, name = tuple(self.vouched(page, new, unit)), f"{line.venue}/{line.symbol}/{frame}"
        if len(fresh) < len(new):
            self.row["unvouched"] += len(new) - len(fresh)
            _note(self.notes, "refused", name, UNVOUCHED, self.now)
        began, landed = self.given.tick(), 0
        try:
            landed = keep(line, "5m" if frame == FIVE else frame, fresh) if fresh else 0
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as refused:  # the batch goes on
            _note(self.notes, "refused", name, f"the writer refused: {refused}", self.now)
        self.row[count] += landed
        self.wrote |= {line} if fresh else set()
        self.took("slowest_page", began, "a page write")

    def from_archive(self, page: Page) -> None:
        """What the broker refused or left empty, asked once of the archive for the line and span:
        its bars go in under their own source; a span it cannot reach, or refuses, is kept."""
        line, frame = page.cell.line, page.frame
        name = f"{line.venue}/{line.symbol}/{frame}"
        first = (self.now - archive.SHORT_REACH[frame]).date()
        if (line, frame) in self.archived or self.spared or self.late():
            return
        self.archived.add((line, frame))
        if page.since < first:
            why = f"it reaches back only to {first}"
            _note(self.notes, "refused", f"{name}/archive", why, self.now)
        got = self.given.archive(line, frame)
        if isinstance(got, Refused):
            _note(self.notes, "refused", f"{name}/archive", got.reason, self.now)
            self.spared = got.reason.startswith(
                archive.Refusing.__name__
            )  # no more asks this batch
            return

        def keep(one: Line, span: str, bits: Sequence[Timed]) -> int:
            with bars.writing(self.home / bars.LIVE, bars.Source.BACKFILL) as round_:
                return round_.timed(one, span, bits)

        today = (self.now + timedelta(1)).date()
        new = [b for b in got if b.start.date() >= page.since]
        self.put(page, new, 1, keep, (page.since, today), "archived")

    def answer(self, page: Page, got: Got) -> None:
        """One page's answer counted and written; a cell all answered rests if it had no bar."""
        cell, line = page.cell, page.cell.line
        t = self.cells.setdefault(cell, {"done": 0, "bars": 0, "why": ""})
        if isinstance(got, Refused):
            kind, why = ("silent" if got.reason.startswith("no answer") else "refused"), got.reason
        else:
            kind, why = ("with_bars", "") if got else ("empty", NONE_GIVEN)
            kind = "silent" if got and self.ended else kind  # not written, so asked again
            if kind == "with_bars":
                keep = history_write.keeper(self.home / bars.LIVE, self.units)
                self.put(page, got, self.units[line.symbol], keep, (page.since, page.until), "bars")
        self.row[kind] += 1
        t["done"] += kind != "silent"
        t["bars"] += kind == "with_bars"
        t["why"] = why or t["why"]
        if kind in ("empty", "refused"):  # kept by line and span with the reason and the date
            _note(self.notes, "refused", f"{line.venue}/{line.symbol}/{page.frame}", why, self.now)
            if (
                page.frame in archive.SHORT_REACH
            ):  # what the broker cannot give is asked of the archive
                self.from_archive(page)
        if t["done"] == self.sent[cell]:
            name = f"{line.venue}/{line.symbol}/{cell.span}"
            self.notes["asked"][name] = f"to {self.last[line.venue, line.symbol]}"
            self.notes["deep"][name] = self.now.date().isoformat()
            if not t["bars"]:
                _note(self.notes, "quiet", name, t["why"], self.now)

    def roll(self, wants: Sequence[Want]) -> None:
        """The lines owed a roll or just written are rolled; one whose roll is slow rests."""
        days: dict[Line, date] = {}
        for w in (w for w in wants if w.frame == "roll" or w.line in self.wrote):
            days[w.line] = min(days.get(w.line, date.max), w.since or date.min)
        for line, day in days.items():
            if self.late():
                break
            began, name = self.given.tick(), f"{line.venue}/{line.symbol}/roll"
            since = max(EPOCH, datetime.combine(day - timedelta(day.weekday()), time(), UTC))
            self.row["rolled"] += history_write.roll(self.home / bars.LIVE, line, self.now, since)
            self.notes["asked"][name] = f"to {self.last[line.venue, line.symbol]}"
            if (took := self.took("slowest_roll", began, f"a roll of {line.symbol}")) > SLOW:
                _note(self.notes, "quiet", name, f"its roll held the writer {took:.1f} s", self.now)


def fill(home: Path, now: datetime, given: Given, simcity: bool, room: float) -> str:
    """One store batch, its words said after the pass's own: what the store owes in order, as many
    pages as its time holds, asked, written, rolled. `simcity`: it is on; `room`: seconds left."""
    notes: dict[str, Any] = {"quiet": {}, "asked": {}, "refused": {}, "daily": {}, "deep": {}}
    with suppress(FileNotFoundError, ValueError):  # none yet, or cut short by a kill: ask anew
        notes |= json.loads(given.notes.read_text("utf-8"))  # bounded: a row a line and span
    venue = {ln.venue: ln for ln in given.known.values()}  # a line for each venue
    due = {v: quality._last_session(ln, now) for v, ln in venue.items()}
    seen, small = scan(home, due), gentle(now, simcity)
    budget, most = min(GENTLE_SECONDS if small else FULL_SECONDS, room - SLACK), given.most
    until, brought = given.tick() + budget, 0
    if budget >= 60 and (brought := dailies(home, seen, due, given, notes, now, until)):
        seen = scan(home, due)
    todo = owed(seen, due, given, notes, now.date(), firsts(home))
    open_ = GENTLE_MOST if small else most
    size = max(1, int(budget / 60 * PAGES_PER_MINUTE * open_ / most))
    wants = chosen(todo, lambda w: 0 if w.frame == "roll" else len(given.plan([w], now)), size)
    daily = f"; {brought} daily bars brought" if brought else ""
    if budget < 60 or not wants:
        given.notes.write_text(json.dumps(notes), "utf-8")
        return say(seen, given, len(todo)) + daily + ("; the pass left no time" if wants else "")
    asked = [w for w in wants if w.frame != "roll"]  # a roll asks the broker nothing
    units = _said(given, home, now, asked, notes)
    asks = given.plan([w for w in asked if w.line.symbol in units], now)
    row: dict[str, Any] = dict.fromkeys(ROW_KEYS, 0)
    row |= {"at": now.isoformat(), "store": True, "small": small, "pages": len(asks)}
    last = {key: reach(got, due[key[0]]) for key, got in seen.items()}
    b = Batch(given, home, now, notes, row, units, last, until)
    b.sent.update(a.cell for a in asks)
    try:
        given.fetch(asks, b.answer, open_, b.late)
        b.roll(wants)
    finally:  # what was asked is kept whatever broke
        given.notes.write_text(json.dumps(notes), "utf-8")
    after = scan(home, due) if row["bars"] or row["rolled"] else seen
    row["left"] = len(owed(after, due, given, notes, now.date(), firsts(home)))
    row["ended"] = "; ".join(b.ended)
    given.record(row)
    more = f"; ENDED: {row['ended']}" if b.ended else ""
    return (
        say(after, given, row["left"])
        + daily
        + (
            f"; this batch ({small or 'full size'}): {row['pages']} pages asked, "
            f"{row['with_bars']} with bars, {row['empty']} empty, {row['refused']} refused, "
            f"{row['bars']} bars landed, {row['archived']} from the archive, "
            f"{row['unvouched']} unvouched, {row['rolled']} rolled{more}"
        )
    )
