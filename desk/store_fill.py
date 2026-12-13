"""store_fill - EVERY HELD LINE'S STALE SPANS ASKED FOR IN TURN, traded lines first (RB-190; his
26 Nov "it rests when all data is green across both databases", 13 Dec "green for all tickers").
After the greenkeeper's own red cells each held line whose newest bar of a span is older than its
venue's last ended session is asked of the broker, in batches as long as their time: each answer is
written as it comes, never over a moment held; what is refused or left empty is kept with why."""

from __future__ import annotations

import json
import sqlite3
import time as clocks
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from contextlib import closing, suppress
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from desk import bars, history_write, listing, quality, venues
from desk.history import Got
from desk.lines import Line
from desk.spans import DAILY, EPOCH, SPANS
from desk.store import STRETCH, Refused

SEEN = ("15m", "30m", "1h", "4h", "1wk", DAILY)
ROW_KEYS = "with_bars empty refused silent bars unvouched rolled slowest_page slowest_roll".split()
FULL_SECONDS, GENTLE_SECONDS, GENTLE_MOST = 20 * 60, 5 * 60, 5  #: a batch's time; small: asks open
PAGES_PER_MINUTE = 60  #: answered with every ask open: 52 to 83, measured 9 to 13 Dec
SLOW, QUIET_DAYS, SLACK = 2.0, 7, 120  #: seconds a write may hold the writer; days a line rests
FILL_ROOT = "store-fill"  #: under the desk's root: one folder of kept listings for each venue
NONE_GIVEN = "the broker answered with no bar"
UNVOUCHED = "outside their day's daily bar as held, or a day with none"
Key = tuple[str, str]  #: a line's venue and symbol
Seen = dict[Key, dict[str, tuple[date | None, bool]]]  #: by line, then span: newest day, fresh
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
    tick: Callable[[], float] = clocks.monotonic


def scan(path: Path, due: Mapping[str, date]) -> Seen:
    """The long database's held rows, (newest day, fresh); a weekly has a week's grace."""
    sql = (
        "SELECT venue, symbol, span, (SELECT max(at) FROM bar WHERE venue = h.venue AND "
        "symbol = h.symbol AND span = h.span) FROM held h WHERE span IN "
        "('15m', '30m', '1h', '4h', '1wk', 'daily')"
    )
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=bars.WAIT)) as db:
        rows = db.execute(sql).fetchall()
    seen: Seen = {}
    for venue, symbol, span, at in (r for r in rows if r[0] in due):
        day = None if at is None else (EPOCH + timedelta(seconds=at)).date()
        day = date.fromordinal(at) if span == DAILY and at else day
        fresh = due[venue] - timedelta(due[venue].weekday() + 7 if span == "1wk" else 0)
        seen.setdefault((venue, symbol), {})[span] = day, day is not None and day >= fresh
    return seen


def _owes(got: Mapping[str, tuple[date | None, bool]]) -> list[tuple[int, date, str, date | None]]:
    """One line's owed frames, (kind, day, frame, first day): 1h is built from 30m, so it asks
    30m (or rolls, when 30m is fresh); 4h joins it; 15m is asked; weeklies roll from dailies."""
    stale = {span for span, (_, fresh) in got.items() if not fresh}
    near = [d for s in ("1h", "4h", "30m") if s in stale and (d := got[s][0])]
    out: list[tuple[int, date, str, date | None]] = []
    if near:
        frame = "30m" if "30m" in stale or "30m" not in got else "roll"
        out.append((0 if "1h" in stale else 1, min(near), frame, min(near)))
    if "15m" in stale and (d := got["15m"][0]):
        out.append((2, d, "15m", d))
    day, week = got.get(DAILY, (None, True))[0], got.get("1wk")
    if day and (not week or not week[0] or not week[1] and (day - week[0]).days >= 7):
        out.append((1, date.min, "roll", week[0] if week else None))
    return out


def owed(
    seen: Seen, due: Mapping[str, date], given: Given, notes: Mapping[str, Any], today: date
) -> list[Want]:
    """What the store owes, by tier, _owes' kind, then oldest; none that rests or was asked."""
    out, quiet, cut = [], notes["quiet"], (today - timedelta(QUIET_DAYS)).isoformat()
    for key, got in seen.items():
        tier = next((n for n, t in enumerate(given.tiers) if key in t), len(given.tiers))
        for kind, day, frame, since in _owes(got) if key in given.known else ():
            name = "/".join(key)
            rest = any(quiet.get(k, {"on": ""})["on"] > cut for k in (name, f"{name}/{frame}"))
            if not rest and notes["asked"].get(f"{name}/{frame}") != due[key[0]].isoformat():
                out.append(((tier, kind, day, key[1]), Want(given.known[key], frame, since)))
    return [want for _, want in sorted(out, key=lambda x: x[0])]


def gentle(now: datetime, simcity: bool) -> str | None:
    """Why a batch is small: a trading day's 08:00-21:00 UK, or SimCity at work; else None."""
    at, day = venues.uk_time(now), venues.uk_time(now).date()
    busy = 8 <= at.hour < 21 and any(venues.sessions(v, day, day) for v in ("LSE", "US"))
    return "a trading day's hours" if busy else "SimCity runs" if simcity else None


def say(seen: Seen, trade: Collection[Key], left: int) -> str:
    """The two figures in words: our lines, and the store span by span; and what is left."""
    own = [f for k, got in seen.items() if k in trade for _, f in got.values()]
    by = {sp: [got[sp][1] for got in seen.values() if sp in got] for sp in SEEN}
    store = ", ".join(f"{sp} {sum(f)} of {len(f)}" for sp, f in by.items())
    ours = f"{sum(own)} of {len(own)} of their spans fresh; whole store, fresh of held: {store}"
    return f"; lines we trade: {ours}; store work left: {left or 'none'}"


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
) -> tuple[dict[str, int], int]:
    """The broker's unit by symbol, and how many lines it will not list (noted, with its reason):
    each venue has its own root, so a London line never takes the New York line's unit."""
    units, gone = {}, 0
    for venue in sorted({w.line.venue for w in wants}):
        mine = list(dict.fromkeys(w.line for w in wants if w.line.venue == venue))
        for symbol, said in given.read(home / FILL_ROOT / venue.lower(), now, mine).items():
            if isinstance(said, listing.Unlisted):
                why = f"the broker lists no unit: {said.reason}"
                _note(notes, "quiet", f"{venue}/{symbol}", why, now)
                gone += 1
            else:
                units[symbol] = said.magnifier
    return units, gone


@dataclass
class Batch:
    """One batch's work: each answer counted and written, then the rolls."""

    given: Given
    home: Path
    now: datetime
    notes: dict[str, dict[str, Any]]
    row: dict[str, Any]
    units: Mapping[str, int]
    due: Mapping[str, date]
    until: float  #: the clock's reading when the batch's time is out
    sent: Counter[Any] = field(default_factory=Counter)  #: pages planned, by cell
    ended: list[str] = field(default_factory=list)
    wrote: set[Line] = field(default_factory=set)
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

    def held(self, line: Line, frame: str, page: Page) -> set[datetime]:
        """The page's moments held in either database: the writer replaces one of any source."""
        since, until = (datetime.combine(d, time(), UTC) for d in (page.since, page.until))
        found: set[datetime] = set()
        for path in (self.home / bars.LIVE, self.home / bars.HISTORY):
            with suppress(LookupError, FileNotFoundError):  # never held there: no moment held
                found |= {b.start for b in bars.timed(path, line, frame, since, until)}
        return found

    def vouched(self, page: Page, got: Sequence[Any]) -> list[Any]:
        """The bars whose own day's held daily bar holds their range, as lab.headstart asks of old
        bars: a split since, or a wrong unit, never enters beside the as-traded bars held."""
        line, kept, unit = page.cell.line, dict[date, Any](), self.units[page.cell.line.symbol]
        with suppress(LookupError, FileNotFoundError):  # no daily held: none vouched for
            kept = {d.day: d for d in bars.daily(self.home / bars.LIVE, line, since=page.since)}
        reach = {d: (b.low * (1 - STRETCH), b.high * (1 + STRETCH)) for d, b in kept.items()}
        own = [(b, b.low / unit, b.high / unit, reach.get(b.start.date())) for b in got]
        return [b for b, low, high, day in own if day and day[0] <= low and high <= day[1]]

    def put(self, page: Page, got: Sequence[Any]) -> None:
        """Write a page's bars that have ended, are vouched for and neither database holds."""
        line, frame = page.cell.line, page.frame
        held, length = self.held(line, frame, page), timedelta(seconds=SPANS[frame].seconds)
        new = [b for b in got if b.start + length <= self.now and b.start not in held]
        fresh, name = tuple(self.vouched(page, new)), f"{line.venue}/{line.symbol}/{frame}"
        if len(fresh) < len(new):
            self.row["unvouched"] += len(new) - len(fresh)
            _note(self.notes, "refused", name, UNVOUCHED, self.now)
        began, keep = self.given.tick(), history_write.keeper(self.home / bars.LIVE, self.units)
        try:
            self.row["bars"] += keep(line, frame, fresh) if fresh else 0
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as refused:  # the batch goes on
            _note(self.notes, "refused", name, f"the writer refused: {refused}", self.now)
        self.wrote |= {line} if fresh else set()
        self.took("slowest_page", began, "a page write")

    def answer(self, page: Page, got: Got) -> None:
        """One page's answer counted and written; a cell all answered rests if it had no bar."""
        cell, line = page.cell, page.cell.line
        t = self.cells.setdefault(cell, {"done": 0, "bars": 0, "why": ""})
        if isinstance(got, Refused):
            kind, why = ("silent" if got.reason.startswith("no answer") else "refused"), got.reason
        else:
            kind, why = ("with_bars", "") if got else ("empty", NONE_GIVEN)
            if got and not self.ended:
                self.put(page, got)
        self.row[kind] += 1
        t["done"] += kind != "silent"
        t["bars"] += kind == "with_bars"
        t["why"] = why or t["why"]
        if kind in ("empty", "refused"):  # kept by line and span with the reason and the date
            _note(self.notes, "refused", f"{line.venue}/{line.symbol}/{page.frame}", why, self.now)
        if t["done"] == self.sent[cell]:
            name = f"{line.venue}/{line.symbol}/{cell.span}"
            self.notes["asked"][name] = self.due[line.venue].isoformat()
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
            self.notes["asked"][name] = self.due[line.venue].isoformat()
            if (took := self.took("slowest_roll", began, f"a roll of {line.symbol}")) > SLOW:
                _note(self.notes, "quiet", name, f"its roll held the writer {took:.1f} s", self.now)


def fill(home: Path, now: datetime, given: Given, simcity: bool, room: float) -> str:
    """One store batch, its words said after the pass's own: what the store owes in order, as many
    pages as its time holds, asked, written, rolled. `simcity`: it is on; `room`: seconds left."""
    notes: dict[str, Any] = {"quiet": {}, "asked": {}, "refused": {}}
    if given.notes.exists():
        notes |= json.loads(given.notes.read_text("utf-8"))  # bounded: a row a line and span
    ends = {ln.venue: ln for ln in given.known.values()}  # a line for each venue
    due = {v: quality._last_session(ln, now) for v, ln in ends.items()}
    seen, trade, small = scan(home / bars.HISTORY, due), given.tiers[0], gentle(now, simcity)
    todo = owed(seen, due, given, notes, now.date())
    budget, most = min(GENTLE_SECONDS if small else FULL_SECONDS, room - SLACK), given.most
    open_ = GENTLE_MOST if small else most
    size = max(1, int(budget / 60 * PAGES_PER_MINUTE * open_ / most))
    wants = chosen(todo, lambda w: 0 if w.frame == "roll" else len(given.plan([w], now)), size)
    if budget < 60 or not wants:
        return say(seen, trade, len(todo)) + ("; the pass left no time" if wants else "")
    units, gone = _said(given, home, now, wants, notes)
    asks = given.plan([w for w in wants if w.frame != "roll" and w.line.symbol in units], now)
    row: dict[str, Any] = dict.fromkeys(ROW_KEYS, 0)
    row |= {"at": now.isoformat(), "store": True, "small": small, "pages": len(asks)}
    b = Batch(given, home, now, notes, row, units, due, given.tick() + budget)
    b.sent.update(a.cell for a in asks)
    given.fetch(asks, b.answer, open_, b.late)
    b.roll(wants)
    given.notes.write_text(json.dumps(notes), "utf-8")
    after = scan(home / bars.HISTORY, due) if row["bars"] or row["rolled"] else seen
    row["left"], row["ended"] = len(owed(after, due, given, notes, now.date())), "; ".join(b.ended)
    given.record(row)
    more = f"; ENDED: {row['ended']}" if b.ended else ""
    more += f"; {gone} lines the broker will not list rest {QUIET_DAYS} days" if gone else ""
    return say(after, trade, row["left"]) + (
        f"; this batch ({small or 'full size'}): {row['pages']} pages asked, "
        f"{row['with_bars']} with bars, {row['empty']} empty, {row['refused']} refused, "
        f"{row['bars']} bars landed, {row['unvouched']} unvouched, {row['rolled']} rolled{more}"
    )
