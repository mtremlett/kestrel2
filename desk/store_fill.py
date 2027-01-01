"""store_fill - EVERY HELD LINE'S STALE SPANS ASKED FOR IN TURN, traded lines first (RB-190; his
13 Dec "green for all tickers"): after the greenkeeper's own red cells each line behind its last
session is asked of the broker in timed batches; each answer is written as it comes, never over a
moment held, and what is refused or left empty is kept with why."""

from __future__ import annotations

import json
import sqlite3
import threading
import time as clocks
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from contextlib import closing, suppress
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from functools import partial
from pathlib import Path
from typing import Any, NamedTuple

from desk import (
    archive,
    backfill,
    bars,
    history_write,
    listing,
    quality,
    store_depth,
    store_words,
    venues,
)
from desk import store_turns as turns
from desk.bars_read import READ_SECONDS
from desk.history import Got
from desk.lines import Line
from desk.spans import DAILY, EPOCH, FIVE, SPANS, Timed
from desk.store import STRETCH, Refused

_ROWS = "with_bars empty refused silent bars archived unvouched rolled slowest_page slowest_roll"
ROW_KEYS = _ROWS.split()
FULL_SECONDS, GENTLE_SECONDS, GENTLE_MOST = 20 * 60, 5 * 60, 5  #: a batch's time; small: asks open
CUT_GRACE = 60  #: seconds past a batch's time a fetch may take to wind down before it is cut
PAGES_PER_MINUTE = 400  #: sizes a batch: full ones ran 1,040 to 1,991 a minute, 30-31 Dec
SLOW, QUIET_DAYS, SLACK, BLIND = 2.0, 7, 120, 3  #: write seconds; rest days; pages unanswered
FILL_ROOT = "store-fill"  #: under the desk's root: one folder of kept listings for each venue
NONE_GIVEN = "the broker answered with no bar"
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
    kind: str = turns.NEWEST  #: the newest bars, or the older ones back to a source's depth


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


def _late(end: float) -> bool:
    return clocks.monotonic() > end


def _both(home: Path, sql: str, *args: Any) -> list[Any]:
    rows: list[Any] = []
    for name in (bars.LIVE, bars.HISTORY):
        uri = (home / name).as_uri()
        with closing(sqlite3.connect(f"{uri}?mode=ro", uri=True, timeout=bars.WAIT)) as db:
            end = clocks.monotonic() + READ_SECONDS
            db.set_progress_handler(partial(_late, end), 100000)
            try:
                rows += db.execute(sql, args).fetchall()
            except sqlite3.OperationalError as stopped:
                if clocks.monotonic() <= end:
                    raise
                raise TimeoutError(f"read of {name} ran past {READ_SECONDS} seconds") from stopped
    return rows


def scan(home: Path, due: Mapping[str, date]) -> Seen:
    """Each held span's (newest day in either database, fresh); a row with no bar is none held."""
    sql = (
        "SELECT venue, symbol, span, (SELECT max(at) FROM bar WHERE venue = h.venue AND "
        "symbol = h.symbol AND span = h.span) n FROM held h WHERE n NOT NULL AND "
        "span IN ('1m','2m','five-minute','10m','15m','30m','1h','4h','1wk','daily')"
    )
    rows = _both(home, sql)
    seen: Seen = {}
    for venue, symbol, span, at in sorted(r for r in rows if r[0] in due):  # the newest is last
        day = date.fromordinal(at) if span == DAILY else (EPOCH + timedelta(seconds=at)).date()
        fresh = due[venue] - timedelta(due[venue].weekday() + 7 if span == "1wk" else 0)
        seen.setdefault((venue, symbol), {})[span] = day, day >= fresh
    return seen


#: a row's next bar by the store's own key: read whole, a pass took over 55 minutes (25 Dec)
_NEXT = """SELECT venue, symbol, span, (SELECT min(at) FROM bar
    WHERE venue = h.venue AND symbol = h.symbol AND span = h.span"""


def firsts(home: Path, also: tuple[str, ...] = ()) -> dict[Key, dict[str, date]]:
    """Each short span's first held day (and that of each span in `also`), in either database."""
    spans, out = (*store_depth.HELD_BACK, *also), dict[Key, dict[str, date]]()
    sql = f"{_NEXT}) n FROM held h WHERE n NOT NULL AND span IN ({','.join('?' * len(spans))})"
    for venue, symbol, span, at in _both(home, sql, *spans):
        day, held = (EPOCH + timedelta(seconds=at)).date(), out.setdefault((venue, symbol), {})
        held[span] = min(day, held.get(span, day))
    return out


def holes(home: Path, since: date | None = None) -> dict[Key, dict[str, date]]:
    """Each line's first session in a short span's held days with a daily bar and none of the
    span's, in either database; a day with no daily bar is one the line never traded.
    Told the last day checked, it walks only later days and finds only holes after that day."""
    spans = store_depth.HELD_BACK.keys() - store_depth.FROM_1M
    after = datetime.combine((since or date.fromordinal(719163)) + timedelta(1), time(), UTC)
    start = 0 if since is None else int(after.timestamp())
    sql = f"WITH RECURSIVE h AS ({_NEXT} AND at >= ?) at FROM held h WHERE span IN "
    sql += f"({','.join('?' * len(spans))}) UNION ALL {_NEXT} AND at >= (h.at / 86400 + 1) * 86400)"
    sql += " FROM h WHERE h.at NOT NULL) SELECT * FROM h WHERE at NOT NULL"
    held: dict[tuple[str, ...], set[int]] = {}
    for *line, at in _both(home, sql, start, *spans):
        held.setdefault(tuple(line), set()).add(at // 86400 + 719163)
    floor = since.toordinal() if since else min(map(min, held.values()), default=0)
    sql = "SELECT h.venue, h.symbol, h.span, b.at FROM held h CROSS JOIN bar b USING (venue, "
    sql += "symbol, span) WHERE h.span = ? AND b.at > ?"
    for *line, day in _both(home, sql, DAILY, floor):
        held.setdefault(tuple(line), set()).add(day)
    sql = f"{_NEXT}) n FROM held h WHERE n >= ?"
    new: dict[tuple[str, ...], int] = {}
    for v, y, p, n in _both(home, sql, start):
        if p in spans:
            new[v, y, p] = min(n // 86400 + 719163, new.get((v, y, p), n))
    sql = "SELECT venue, symbol, span, NULL FROM held h WHERE EXISTS (SELECT 1 FROM bar WHERE "
    sql += "venue = h.venue AND symbol = h.symbol AND span = h.span AND at < ?)"
    older = {tuple(r[:3]) for r in _both(home, sql, start)}  # a bar held before: not a new line
    new = {k: day for k, day in new.items() if k not in older}
    out: dict[Key, dict[str, date]] = {}
    for (venue, symbol, span), days in held.items():
        traded = held.get((venue, symbol, DAILY), set()) - days
        low = max(since.toordinal(), new.get((venue, symbol, span), 0)) if since else min(days)
        if span != DAILY and (gap := [d for d in traded if low < d < max(days)]):
            out.setdefault((venue, symbol), {})[span] = date.fromordinal(min(gap))
    return out


def _owes(got: Mapping[str, tuple[date, bool]]) -> list[tuple[int, date, str, date | None]]:
    """One line's owed (kind, day, frame, first day): 1h, 4h from 30m; 15m asked; weeklies roll."""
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
    """The last day short bars can enter: the last held daily's, or the venue's last session."""
    return min(due, got[DAILY][0]) if DAILY in got else due


def owed(
    seen: Seen,
    due: Mapping[str, date],
    given: Given,
    notes: Mapping[str, Any],
    today: date,
    first: Mapping[Key, Mapping[str, date]] | None = None,
    gaps: Mapping[Key, Mapping[str, date]] | None = None,
) -> list[Want]:
    """What the store owes: newest before older, each by tier, turn, kind, then least behind."""
    out, quiet, cut = [], notes["quiet"], (today - timedelta(QUIET_DAYS)).isoformat()
    for key, got in seen.items():
        tier = next((n for n, t in enumerate(given.tiers) if key in t), len(given.tiers))
        last = reach(got, due[key[0]])
        deep = store_depth.owed_back((first or {}).get(key, {}), today)
        reach_of = {s: store_depth.reach(s, today) for s in deep}  # else 1m's
        wants = {(3, d, s if d == reach_of[s] else "roll", d) for s, (d, _) in deep.items()}
        owes = _owes(got) + [(3, d, s, d) for s, d in (gaps or {}).get(key, {}).items()]
        for kind, day, frame, since in owes + list(wants) if key in given.known else ():
            name, of = "/".join(key), f"{'/'.join(key)}/{frame}"
            rest = any(quiet.get(k, {"on": ""})["on"] > cut for k in (name, of))
            ask = turns.OLDER if (kind, day, frame, since) in wants else turns.NEWEST
            if not (rest or turns.taken(notes, ask, of, last)) and (frame == "roll" or day < last):
                want = Want(given.known[key], frame, since, ask)
                out.append(((tier, kind, -day.toordinal(), key[1]), want))
    return sorted(turns.in_turns(out), key=lambda want: want.kind == turns.OLDER)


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
    landed, said = backfill.bring(
        home, behind, kept, now, lambda: given.tick() > until, notes["unread"]
    )
    for name, why in said.items():
        _note(notes, "refused", name, why, now)
    return landed


def gentle(now: datetime, simcity: bool) -> str | None:
    """Why a batch is small: a trading day's 08:00-21:00 UK, or SimCity at work; else None."""
    at, day = venues.uk_time(now), venues.uk_time(now).date()
    busy = 8 <= at.hour < 21 and any(venues.sessions(v, day, day) for v in ("LSE", "US"))
    return "a trading day's hours" if busy else "SimCity runs" if simcity else None


def chosen(todo: Sequence[Want], pages: Callable[[Want], int], size: int) -> list[Want]:
    """The first wants whose pages fit, one venue a symbol; a first one over the size, alone."""
    taken, total, owner = list[Want](), 0, dict[str, Line]()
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
    notes: dict[str, Any]
    row: dict[str, Any]
    units: Mapping[str, int]
    last: Mapping[Key, date]  #: each line's `reach`
    until: float  #: the clock's reading when the batch's time is out
    wants: Sequence[Want]  #: what the batch was given to ask, each of its kind of ask
    sent: Counter[Any] = field(default_factory=Counter)  #: pages planned, by cell
    ended: list[str] = field(default_factory=list)
    wrote: set[Line] = field(default_factory=set)
    spared: bool = False  #: the archive turned an ask away: it is asked no more this batch
    archived: set[tuple[Line, str]] = field(default_factory=set)  #: asked of the archive
    cells: dict[Any, dict[str, Any]] = field(default_factory=dict)
    began: float = 0.0  #: the clock as the first page was asked
    answered: int = 0  #: pages the broker answered
    ended_at: float = 0.0  #: the clock as the last page was answered or given up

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
    ) -> bool:
        """Write a page's bars that have ended, are vouched for and neither database holds. A
        page with a store step, read or write, cut at its time is named and gives False."""
        line, frame = page.cell.line, FIVE if page.frame == "5m" else page.frame
        name = f"{line.venue}/{line.symbol}/{frame}"
        length = timedelta(seconds=SPANS[frame].seconds)
        cut = self.notes["unread"]
        before = len(cut)
        with store_words.named(cut, name):  # cut: the page is asked again
            held = self.held(line, frame, days)
            new = [b for b in got if b.start + length <= self.now and b.start not in held]
            fresh = tuple(self.vouched(page, new, unit))
            if len(fresh) < len(new):
                self.row["unvouched"] += len(new) - len(fresh)
                _note(self.notes, "refused", name, UNVOUCHED, self.now)
            began, landed = self.given.tick(), 0
            try:
                landed = keep(line, "5m" if frame == FIVE else frame, fresh) if fresh else 0
            except store_words.STORE_CUT:  # reason: a cut write is no refusal: `named` says it
                raise
            except (ValueError, OSError, RuntimeError, sqlite3.Error) as refused:  # goes on
                _note(self.notes, "refused", name, f"the writer refused: {refused}", self.now)
            self.row[count] += landed
            self.wrote |= {line} if fresh else set()
            self.took("slowest_page", began, "a page write")
        return len(cut) == before

    def from_archive(self, page: Page) -> bool:
        """What the broker refused or left empty, asked once of the archive for the line and span:
        its bars go in under their own source; a span it cannot reach, or refuses, is kept.
        False: the write of its bars was cut at its time, so the page is still owed."""
        line, frame = page.cell.line, page.frame
        name = f"{line.venue}/{line.symbol}/{frame}/archive"
        first = (self.now - archive.SHORT_REACH[frame]).date()
        if (line, frame) in self.archived or self.spared or self.late():
            return True
        self.archived.add((line, frame))
        if page.since < first:
            _note(self.notes, "refused", name, f"it reaches back only to {first}", self.now)
        got = self.given.archive(line, frame)
        if isinstance(got, Refused):
            _note(self.notes, "refused", name, got.reason, self.now)
            self.spared = got.reason.startswith(archive.Refusing.__name__)  # no more asks
            return True

        def keep(one: Line, span: str, bits: Sequence[Timed]) -> int:
            with bars.writing(self.home / bars.LIVE, bars.Source.BACKFILL) as round_:
                return round_.timed(one, span, bits)

        live = venues.open_at(line.venue, self.now)  # a session still trading is never kept
        new = [b for b in got if page.since <= b.start.date() and (not live or b.start < live.open)]
        return self.put(
            page, new, 1, keep, (page.since, (self.now + timedelta(1)).date()), "archived"
        )

    def sight(self) -> None:
        """BLIND ends the batch at three pages unanswered, none answered, and is kept in the notes:
        the next batch ends at its first unanswered page; an answered page forgets it."""
        if any(self.row[k] for k in ROW_KEYS[:3]):  # answered: the last pass's blindness is over
            self.notes.pop("blind", None)
        elif self.row["silent"] == (most := 1 if "blind" in self.notes else BLIND):
            again = "still " * (most == 1)  # a pass after a blind one asks one page first
            self.ended.append(f"the broker is {again}BLIND: {most} pages unanswered, none answered")
            self.notes["blind"] = {"on": self.now.isoformat()}

    def answer(self, page: Page, got: Got) -> None:
        """One page's answer counted and written; a cell all answered rests if it had no bar."""
        cell, line = page.cell, page.cell.line
        why_not = got.reason if isinstance(got, Refused) else ""
        if not why_not.startswith("the broker was not asked"):
            self.ended_at = self.given.tick()
            self.answered += not why_not.startswith("no answer")
        t = self.cells.setdefault(cell, {"done": 0, "bars": 0, "why": ""})
        if isinstance(got, Refused):
            kind, why = ("silent" if got.reason.startswith("no answer") else "refused"), got.reason
        else:
            kind, why = ("with_bars", "") if got else ("empty", NONE_GIVEN)
            kind = "silent" if got and self.ended else kind  # not written, so asked again
            if kind == "with_bars":
                keep = history_write.keeper(self.home / bars.LIVE, self.units)
                wrote = self.put(  # a page cut at its time is not written: asked again
                    page, got, self.units[line.symbol], keep, (page.since, page.until), "bars"
                )
                kind = "with_bars" if wrote else "silent"
        self.row[kind] += 1
        self.sight()
        still = False  # the archive's bars for it are still to be written
        t["bars"] += kind == "with_bars"
        t["why"] = why or t["why"]
        if kind in ("empty", "refused"):  # kept by line and span with the reason and the date
            _note(self.notes, "refused", f"{line.venue}/{line.symbol}/{page.frame}", why, self.now)
            if page.frame in archive.SHORT_REACH:  # what the broker cannot give, of the archive
                still = not self.from_archive(page)
        t["done"] += kind != "silent" and not still
        if t["done"] == self.sent[cell]:
            name = f"{line.venue}/{line.symbol}/{cell.span}"
            kinds = {w.kind for w in self.wants if (w.line, w.frame) == (line, cell.span)}
            turns.mark(self.notes, kinds, name, self.last[line.venue, line.symbol])
            if not t["bars"]:
                _note(self.notes, "quiet", name, t["why"], self.now)

    def speed(self) -> dict[str, float]:
        """The broker's seconds and pages a minute; no page asked, or no time passed: not known."""
        took = self.ended_at - self.began if self.ended_at else 0.0
        if took <= 0:
            return {}
        return {"fetch_seconds": took, "pages_a_minute": round(self.answered * 60 / took)}

    def roll(self, wants: Sequence[Want]) -> set[Line]:
        """The lines owed a roll or just written are rolled; one whose roll is slow rests."""
        days: dict[Line, date] = {}
        for w in (w for w in wants if w.frame == "roll" or w.line in self.wrote):
            days[w.line] = min(days.get(w.line, date.max), w.since or date.min)
        made = set[Line]()
        for line, day in days.items():
            if self.late():
                break
            began, name = self.given.tick(), f"{line.venue}/{line.symbol}/roll"
            since = max(EPOCH, datetime.combine(day - timedelta(day.weekday()), time(), UTC))
            with store_words.named(self.notes["unread"], name):  # cut: owed, the others go on
                self.row["rolled"] += history_write.roll(
                    self.home / bars.LIVE, line, self.now, since
                )
                made.add(line)
                kinds = {w.kind for w in self.wants if w.line == line}  # a roll's, or what wrote
                turns.mark(self.notes, kinds, name, self.last[line.venue, line.symbol])
                if (took := self.took("slowest_roll", began, f"a roll of {line.symbol}")) > SLOW:
                    _note(self.notes, "quiet", name, f"its roll held the writer {took:.1f} s",
                          self.now)  # fmt: skip
        return made


def _split(
    todo: Sequence[Want], given: Given, now: datetime, size: int
) -> tuple[list[Want], list[Want]]:
    """The owed rolls, which ask the broker nothing, so outside the page cut; the asks in it."""
    rolls, asks = ([w for w in todo if (w.frame == "roll") is r] for r in (True, False))
    return rolls, chosen(asks, lambda w: len(given.plan([w], now)), size)


class _Asker(threading.Thread):
    """The asker run on its own thread, its error kept to be raised on the batch's thread."""

    def __init__(self, b: Batch, asks: list[Page], open_: int) -> None:
        super().__init__(daemon=True)
        self.lock, self.cut, self.finished = threading.Lock(), False, False
        self.error: Exception | None = None
        self.b, self.asks, self.open_ = b, asks, open_

    def answer(self, page: Page, got: Got) -> None:
        """An answer is written unless the fetch was given up."""
        with self.lock:
            if not self.cut:
                self.b.answer(page, got)

    def run(self) -> None:
        try:
            self.b.given.fetch(self.asks, self.answer, self.open_, self.b.late)
            self.finished = True
        except (OSError, RuntimeError, ValueError, LookupError, sqlite3.Error) as broke:
            self.error = broke


def _fetch(b: Batch, asks: list[Page], open_: int) -> None:
    """A fetch still running when the batch's time is out is given up, named, and its later
    answers dropped (25 Dec: a fetch held the job an hour)."""
    asker = _Asker(b, asks, open_)
    b.began = b.given.tick()
    asker.start()
    while asker.is_alive():
        asker.join(0.05)
        if asker.is_alive() and b.given.tick() > b.until + CUT_GRACE:
            with asker.lock:
                asker.cut = True
            b.ended_at = b.given.tick()  # the pages still out are given up now
            b.ended.append("a fetch cut at its time")
            return
    if asker.error:
        raise asker.error
    if not asker.finished:
        raise RuntimeError("the fetch thread died of an error its traceback names")


def _roll_and_ask(
    b: Batch, asks: list[Page], open_: int, rolls: list[Want], asked: list[Want], seconds: float
) -> None:
    """Owed rolls first, in `seconds`: cut with the asks, 5859 cells stayed short (1 Jan 27)."""
    until, b.until = b.until, min(b.until, b.given.tick() + seconds)
    made = b.roll(rolls)
    b.until = until
    slow, b.ended[:] = b.ended[:], []  # a slow one does not end the asking
    left = [w for w in rolls if w.line not in made]
    _fetch(b, asks, open_)
    b.ended[:0] = slow  # but it is said, and no roll follows it
    b.roll(left + asked)


def _holes_kept(home: Path, notes: dict[str, Any], now: datetime) -> dict[Key, dict[str, date]]:
    """The holes owed: the earlier passes' kept in the notes (each checked again), plus those found
    after the last pass's day; the next search starts from yesterday, whatever is still owed.
    A search out of its time leaves the kept holes and day, and marks `holes_cut`."""
    kept = notes.get("holes") or {"day": None, "found": []}
    since = date.fromisoformat(kept["day"]) if kept["day"] else None
    out: dict[Key, dict[str, date]] = {}
    sql = "SELECT 1 FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at >= ? AND at < ?"
    for venue, symbol, span, day in kept["found"]:
        low = (date.fromisoformat(day).toordinal() - 719163) * 86400
        held = False  # a check cut at its time leaves the hole owed
        with store_words.named(notes.setdefault("unread", []), f"hole {venue}/{symbol}/{span}"):
            held = bool(_both(home, sql, venue, symbol, span, low, low + 86400))
        if not held:  # else it was filled
            out.setdefault((venue, symbol), {})[span] = date.fromisoformat(day)
        else:  # filled: the line's later holes are searched for from that day
            back = date.fromisoformat(day) - timedelta(1)
            since = None if kept["day"] is None else min(since or back, back)
    notes.pop("holes_cut", None)
    try:
        new = holes(home, since)
    except store_words.STORE_CUT:  # said as HOLE SEARCH NOT FINISHED; the next pass asks again
        notes["holes_cut"] = True
        return out
    for key, spans in new.items():
        for span, day in spans.items():
            out.setdefault(key, {})[span] = min(day, out.get(key, {}).get(span, day))
    found = [[*k, s, d.isoformat()] for k, spans in out.items() for s, d in spans.items()]
    notes["holes"] = {"day": (now.date() - timedelta(1)).isoformat(), "found": found}
    return out


def fill(home: Path, now: datetime, given: Given, simcity: bool, room: float) -> str:
    """One store batch, its words said after the pass's own: what the store owes in order, as many
    pages as its time holds, asked, written, rolled. `simcity`: it is on; `room`: seconds left."""
    notes: dict[str, Any] = {"quiet": {}, "asked": {}, "refused": {}, "daily": {}}
    with suppress(FileNotFoundError, ValueError):  # none yet, or cut short by a kill: ask anew
        notes |= json.loads(given.notes.read_text("utf-8"))  # bounded: a row a line and span
    notes["unread"] = []  # this pass's cut store steps, each said
    due = {ln.venue: quality._last_session(ln, now) for ln in given.known.values()}  # per venue
    try:  # a read cut at its time is said as a FAULT; with nothing read, nothing is asked
        seen, small = scan(home, due), gentle(now, simcity)
    except store_words.STORE_CUT:
        return store_words.unread(["newest bars"]) + "; nothing asked this pass"
    budget, most = min(GENTLE_SECONDS if small else FULL_SECONDS, room - SLACK), given.most
    until, brought = given.tick() + budget, 0
    if budget >= 60 and (brought := dailies(home, seen, due, given, notes, now, until)):
        with store_words.named(notes["unread"], "newest bars"):
            seen = scan(home, due)
    first: dict[Key, dict[str, date]] = {}
    with store_words.named(notes["unread"], "first bars"):
        first = firsts(home)
    gaps = _holes_kept(home, notes, now)
    todo = owed(seen, due, given, notes, now.date(), first, gaps)
    open_ = GENTLE_MOST if small else most
    size = max(1, int(budget / 60 * PAGES_PER_MINUTE * open_ / most))
    rolls, asked = _split(todo, given, now, size)
    wants = rolls + asked
    daily = f"; {brought} daily bars brought" if brought else ""
    if budget < 60 or not wants:
        given.notes.write_text(json.dumps(notes), "utf-8")
        told = store_words.say(seen, given.known, given.tiers, len(todo), gaps, notes) + daily
        return told + ("; the pass left no time" if wants else "")
    units = _said(given, home, now, asked, notes)
    asks = given.plan([w for w in asked if w.line.symbol in units], now)
    row: dict[str, Any] = dict.fromkeys(ROW_KEYS, 0) | {"at": now.isoformat(), "store": True}
    row |= {"small": small, "pages": len(asks)}
    last = {key: reach(got, due[key[0]]) for key, got in seen.items()}
    b = Batch(given, home, now, notes, row, units, last, until, wants)
    b.sent.update(a.cell for a in asks)
    try:
        _roll_and_ask(b, asks, open_, rolls, asked, budget / 2)
    finally:  # what was asked is kept whatever broke
        given.notes.write_text(json.dumps(notes), "utf-8")
    after = seen
    with store_words.named(notes["unread"], "newest bars"):
        after = scan(home, due) if row["bars"] or row["rolled"] else seen
    left = len(owed(after, due, given, notes, now.date(), first, gaps))
    row |= {"left": left, "ended": "; ".join(b.ended)} | b.speed()
    given.record(row)
    told = store_words.say(after, given.known, given.tiers, row["left"], gaps, notes)
    return told + daily + store_words.batch(row, small, bool(b.ended))
