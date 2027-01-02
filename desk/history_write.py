"""history_write - THE BROKER'S PULLED BARS LET INTO THE DATABASE: what desk.history.pull gives
for one line in one timeframe is written, under the source IBKR, through the one writer
(desk.bars) in a round of its own, so a pull stopped anywhere has kept every answer it was
given. A refused line adds nothing. A bar off its timeframe's marks is refused loudly (the
bars are not yet re-aligned to the venue's session: left to a later step)."""

from __future__ import annotations

import os
import sys
import time as clocks
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from desk import backfill, bars, history, history_pace, listing, paper, rollup, venues
from desk.bars_units import LEAP
from desk.history import Ask, Got
from desk.lines import DEEP_LINES, POLLED_LINES, Line
from desk.rollup import Candle
from desk.spans import EPOCH, FIVE, SPANS, Five, Timed
from desk.store import Bar, Refused

Keep = Callable[[Line, str, Got], int]
Page = Callable[[Line, str, date], Got]  #: a deep page: line, frame, the day it ends before
BATCH = 2000  #: bars of one frame a round of a roll holds the write lock for (O205)
PASS_SECONDS = 2400.0  #: the greenkeeper's whole pass: inside the runner's 3300 s kill (pattern 24)
LIMIT = 50  #: asks in one run: at the pacing, inside the broker's 60 in ten minutes


def _timed(frame: str, one: Bar | Candle) -> Timed:
    """A pulled bar as the store's bar of the timeframe: a day's bar starts at its midnight UTC."""
    if isinstance(one, Bar):
        start = datetime.combine(one.day, time(), UTC)
        return Timed(frame, start, one.open, one.high, one.low, one.close, one.volume)
    return Timed(frame, one.start, one.open, one.high, one.low, one.close, one.volume)


def _in_unit(path: Path, line: Line, frame: str, got: tuple[Bar | Candle, ...]) -> tuple[Any, ...]:
    """A short frame's pulled bars less those whose close is over three times, or under a third,
    of the held bar before and of the one after it (a day's own rule, desk.bars_units): each
    is named on stderr with its line and moment. A bar with no neighbour held is not judged."""
    short = [b for b in got if isinstance(b, Candle)]
    if frame == "1d" or not short:
        return got
    lo, hi = min(b.start for b in short) - timedelta(days=1), max(b.start for b in short)
    hi += timedelta(days=1)
    try:
        read = bars.five(path, line, lo, hi) if frame == "5m" else None
        near = read if read is not None else bars.timed(path, line, frame, lo, hi)
    except (LookupError, FileNotFoundError):  # nothing held for the line: nothing to judge by
        return got
    kept: list[Any] = []
    for one in got:
        if not isinstance(one, Candle):
            kept.append(one)
            continue
        side = [h.close for h in near if h.start < one.start][-1:]
        side += [h.close for h in near if h.start > one.start][:1]
        if side and all(not c / LEAP <= one.close <= c * LEAP for c in side):
            sys.stderr.write(
                f"{line.symbol} on {line.venue}: {one.start:%Y-%m-%d %H:%M} {frame} bar is in"
                " another unit from the bars held beside it: not kept\n"
            )
            continue
        kept.append(one)
    return tuple(kept)


def keeper(path: Path, units: Mapping[str, int]) -> Keep:
    """The `keep` a pull takes: each answer written to the store at path as it comes, its prices
    turned into the line's currency by the unit the broker lists the line in (units, by symbol;
    history.scaled), saying how many bars landed (none for a refusal). A line with no unit
    is a KeyError: its prices are not guessed."""

    def keep(line: Line, frame: str, got: Got) -> int:
        if not isinstance(got, tuple):
            return 0
        got = tuple(history.scaled(b, units[line.symbol]) for b in got)
        got = _in_unit(path, line, frame, got)
        with bars.writing(path, bars.Source.IBKR) as round_:
            if frame == "1d":
                return round_.days(line, (b for b in got if isinstance(b, Bar)))
            if frame == "5m":
                return round_.five(
                    line,
                    (
                        Five(c.start, c.open, c.high, c.low, c.close, c.volume)
                        for c in got
                        if isinstance(c, Candle)
                    ),
                )
            return round_.timed(line, frame, (_timed(frame, b) for b in got))

    return keep


HOURLY = ("1h", "4h")  #: the timeframes built from held 30-minute bars, not asked of the broker
HALF = timedelta(minutes=30)
FROM_ONE = ("2m", "10m")  #: the timeframes built from held one-minute bars
FROM_FIVE = ("15m", "30m")  #: the timeframes built from held five-minute bars
ROLL_REACH = timedelta(weeks=2)  #: a round's reach: the longest rolled span (1wk) and one more


def recent(now: datetime) -> datetime:
    """Where a 5-minute round's roll-up starts: the Monday at or before ROLL_REACH back from now, so
    every bar it builds is whole; older bars cannot have changed since the last round (pattern 26:
    the whole history re-read every round outgrew the round)."""
    back = (now - ROLL_REACH).date()
    return datetime.combine(back - timedelta(days=back.weekday()), time(), UTC)


def built(venue: str, candles: Iterable[Candle], frame: str) -> list[Candle]:
    """The venue's 30-minute candles as bars of frame (1h or 4h) on the store's UTC marks: a bar
    only where every half hour the session holds in its interval is there; none otherwise."""
    length = timedelta(seconds=SPANS[frame].seconds)
    groups: dict[datetime, list[Candle]] = {}
    for one in sorted(candles, key=lambda c: c.start):
        if venues.sessions(venue, one.start.date(), one.start.date()):
            groups.setdefault(EPOCH + (one.start - EPOCH) // length * length, []).append(one)
    made = []
    for start, group in groups.items():
        session = venues.hours(venue, start.date())
        due = [start + HALF * n for n in range(length // HALF)]
        if [c.start for c in group] == [t for t in due if session.open <= t < session.close]:
            made.append(Candle(start, group[0].open, max(c.high for c in group),
                min(c.low for c in group), group[-1].close, sum(c.volume for c in group),
                bars.Source.ROLLUP_30M.value))  # fmt: skip
    return made


def _held(path: Path, line: Line, span: str, now: datetime, since: datetime) -> list[Candle]:
    """The line's bars of one span from since up to now as held (a day's at its midnight UTC),
    none if the store never held the span."""
    try:
        if span == "1d":
            days = bars.daily(path, line, since=since.date())  # its days from since alone
            return [Candle(datetime.combine(b.day, time(), UTC), b.open, b.high, b.low, b.close,
                           b.volume, "ibkr") for b in days]  # fmt: skip
        got = bars.five(path, line, since, now) if span == "5m" else bars.timed(
            path, line, span, since, now)  # fmt: skip
    except LookupError:  # the store never held this span for the line: none to build from
        return []
    return [Candle(b.start, b.open, b.high, b.low, b.close, b.volume, "ibkr") for b in got]


def _made(path: Path, line: Line, now: datetime, since: datetime) -> dict[str, list[Candle]]:
    """The line's 2m, 10m, 15m, 30m, 1h, 4h and weekly bars as built from the finer bars held
    from since (a Monday's midnight, or EPOCH) up to now."""
    halves, fives, days, ones = (
        _held(path, line, s, now, since) for s in ("30m", "5m", "1d", "1m")
    )
    made = {f: rollup.rollup(line.venue, ones, f, "1m") for f in (*FROM_ONE, "5m")}
    made |= {f: rollup.rollup(line.venue, fives, f, "5m") for f in FROM_FIVE}
    held = {c.start for c in halves}  # a half hour held stays; the ones rolled just now fill gaps
    halves = sorted([*halves, *(c for c in made["30m"] if c.start not in held)],
                    key=lambda c: c.start)  # fmt: skip
    made |= {f: built(line.venue, halves, f) for f in HOURLY}
    return {**made, "1wk": rollup.weekly(line.venue, days)}


def roll(path: Path, line: Line, now: datetime, since: datetime = EPOCH) -> int:
    """Build the line's 1h, 4h and weekly bars from the 30-minute and daily bars the database
    holds from since and add them: a bar already held, pulled or not, stays. Says how many
    landed."""
    return _rolled(path, line, _made(path, line, now, since))


def _rolled(path: Path, line: Line, made: Mapping[str, list[Candle]]) -> int:
    """The bars made for the line added, a batch a round: how many landed."""
    landed = 0
    for source, frames in (
        (bars.Source.ROLLUP_1M, FROM_ONE),
        (bars.Source.ROLLUP_5M, FROM_FIVE),
        (bars.Source.ROLLUP_30M, HOURLY),
        (bars.Source.ROLLUP_1D, ("1wk",)),
    ):
        for f in frames:
            if not any(made[g] for g in frames):
                continue  # no bar of the group: no round at all
            for at in range(0, max(len(made[f]), 1), BATCH):  # a batch a round, never the history
                with bars.writing(path, source) as round_:
                    landed += round_.timed(
                        line, f, (_timed(f, c) for c in made[f][at : at + BATCH])
                    )
    for at in range(0, len(made["5m"]), BATCH):
        with bars.writing(path, bars.Source.ROLLUP_1M) as round_:
            landed += round_.five(line, (Five(c.start, c.open, c.high, c.low, c.close, c.volume)
                                         for c in made["5m"][at : at + BATCH]))  # fmt: skip
    return landed


def clashes(path: Path, line: Line, now: datetime, since: datetime = EPOCH) -> list[str]:
    """A fault for each bar built from since that a bar already held for its moment does not
    match in open, high, low or close (a pulled bar stays; the disagreement is recorded)."""
    return _clashed(path, line, now, since, _made(path, line, now, since))


def _clashed(
    path: Path, line: Line, now: datetime, since: datetime, made: Mapping[str, list[Candle]]
) -> list[str]:
    """A fault for each bar made from since that the bar held for its moment differs from."""
    faults = []
    for frame, candles in made.items():
        try:
            got = bars.five(path, line, since, now) if frame == "5m" else bars.timed(
                path, line, frame, since, now)  # fmt: skip
        except LookupError:  # the store never held this span: no held bar to differ from
            continue
        have = {b.start: b for b in got}
        for c in candles:
            one = have.get(c.start)
            if one and (one.open, one.high, one.low, one.close) != (c.open, c.high, c.low, c.close):
                why = "closing price split, the broker's bar stands" if _closing_split(
                    line, frame, c, one) else "rolled and held differ"  # fmt: skip
                faults.append(f"{line.symbol} {frame} {c.start:%Y-%m-%d %H:%M}: {why}")
    return faults


def _closing_split(line: Line, frame: str, built_: Candle, held_: Timed | Five) -> bool:
    """The session's last bar of a frame, split from its minutes by the closing price alone: the
    broker's bar carries the venue's official close, the minutes' last trade."""
    day = built_.start.date()
    if frame == "1wk" or not venues.sessions(line.venue, day, day):
        return False
    end = built_.start + timedelta(seconds=SPANS[FIVE if frame == "5m" else frame].seconds)
    return end == venues.hours(line.venue, day).close and (held_.open, held_.high, held_.low) == (
        built_.open,
        built_.high,
        built_.low,
    )


def green(
    path: Path, lines: Iterable[Line], now: datetime,
    limit: float = PASS_SECONDS, clock: Callable[[], float] = clocks.monotonic,
) -> tuple[int, list[str]]:  # fmt: skip
    """THE GREENKEEPER'S PASS over the lines' whole histories: how many bars rolled, and the
    faults. One line at a time (pattern 26, chat 507): its history read once, its faults told
    and its bars rolled before the next line's read begins, so a writer waits one batch. The pass
    has one deadline (pattern 24): past `limit` seconds no line begins, each left is a fault."""
    rolled, ends = 0, clock() + limit
    faults: list[str] = []
    waiting = list(lines)
    for n, line in enumerate(waiting):
        if clock() >= ends:
            return rolled, faults + [f"not reached: {x.symbol}" for x in waiting[n:]]
        made = _made(path, line, now, EPOCH)
        faults += _clashed(path, line, now, EPOCH, made)
        rolled += _rolled(path, line, made)
    return rolled, faults


def held(path: Path, lines: Iterable[Line]) -> set[Ask]:
    """The asks the database already holds bars of from the broker: what a pull has done."""
    done: set[Ask] = set()
    for line in lines:
        for frame in history.PULLED:
            try:
                have = bars.sources(path, line, bars.DAILY if frame == "1d" else frame)
            except (FileNotFoundError, LookupError):  # nothing written yet for it: not done
                continue
            if have.get(bars.Source.IBKR):
                done.add((line, frame))
    return done


def _midnight(day: date) -> datetime:
    """The day's midnight UTC."""
    return datetime.combine(day, time(), UTC)


ENDED = (bars.Source.IBKR,)  #: the source a finished deep walk is kept under
_SPAN = "deep-{}"  #: the cell's span for a frame's deep walk, resting the day it ended


def _ended(path: Path, line: Line, frame: str, day: date) -> None:
    """The line's frame is walked as far back as the broker gave today: it rests today, and is asked
    again tomorrow (an empty page may be a quiet gateway, never a lifetime verdict)."""
    backfill.keep_cell_empty(path, line, _SPAN.format(frame), ENDED, day)


def _walk(
    path: Path, line: Line, frame: str, floor: date, now: datetime, ways: tuple[Page, Keep],
    room: int | None,
) -> tuple[str, int]:  # fmt: skip
    """One line's walk back, a page at a time, each from the oldest broker bar the store
    holds (so a stopped run goes on where it stopped): how it ended, and the pages asked. Each page
    is kept, then rolled over its own days alone (from the Monday before them). A refusal, an
    unheard page or no progress ends the line, named; Busy ends the run."""
    (page, keep), asked, name = ways, 0, f"{line.symbol} {frame}"
    if _SPAN.format(frame) in {s for x, s in backfill.cells_empty(path, ENDED, now.date())
                               if x == line.symbol}:  # fmt: skip
        return f"{name}: the broker had nothing older today, done", 0
    while room is None or asked < room:
        old = bars.oldest(path, line, frame)
        if old and old.date() <= floor:
            return f"{name}: back to {old.date()}, done", asked
        end = old.date() + timedelta(1) if old else now.date()
        try:
            got = page(line, frame, end)
        except TimeoutError as silent:
            return f"{name}: the page before {end} unheard, the next run asks it: {silent}", asked
        asked += 1
        if isinstance(got, Refused):
            return f"{name}: the broker refused the page before {end}: {got.reason}", asked
        if not got:
            _ended(path, line, frame, now.date())
            return f"{name}: the broker has nothing before {end}, done", asked
        keep(line, frame, got)
        start = end - timedelta(history.DEEP_REACH[frame])
        roll(path, line, _midnight(end), _midnight(start - timedelta(start.weekday())))
        if bars.oldest(path, line, frame) == old:
            _ended(path, line, frame, now.date())
            return f"{name}: the page before {end} brought nothing older, done", asked
    return f"{name}: stopped at its page limit", asked


def deep(
    path: Path, lines: Sequence[Line], units: Mapping[str, int], frame: str, year: int,
    now: datetime, wait: history.Wait, pages: int | None = None,
    clock: history.Clock = clocks.monotonic,
) -> list[str]:  # fmt: skip
    """THE DEEP PULL: each line's frame of bars walked back to the first of year, a page at a time
    as the pages go on from the store's oldest broker bar; says how each line ended, in words.
    Not in a desk round: the run ends there, no page asked."""
    ways = (history_pace.asker(now, wait, clock), keeper(path, units))
    left, told = pages, list[str]()
    for line in lines:
        try:
            ended, used = _walk(path, line, frame, date(year, 1, 1), now, ways, left)
        except history.Busy as busy:
            return [*told, str(busy)]
        told.append(ended)
        left = None if left is None else left - used
    return told


def deep_pass(
    path: Path, lines: Sequence[Line], units: Mapping[str, int], frames: Sequence[str],
    now: datetime, wait: history.Wait, pages: int | None = None,
    clock: history.Clock = clocks.monotonic, ends: float | None = None,
) -> list[str]:  # fmt: skip
    """THE GREENKEEPER'S DEEP PAGES: one a line a frame, from the line's oldest broker bar, asked
    until a round, the broker's pacing (Busy), `pages` or the job's deadline `ends` (rest named)."""
    told, ways = list[str](), (history_pace.asker(now, wait, clock, ends), keeper(path, units))
    for frame in frames:
        for line in lines:
            if pages is not None and pages <= 0:
                return told
            if ends is not None and clock() >= ends:
                told.append(f"not reached: {line.symbol} {frame}")
                continue
            try:
                ended, used = _walk(path, line, frame, EPOCH.date(), now, ways, 1)
            except history.Busy as busy:
                return [*told, str(busy)]
            except history_pace.Late:
                told.append(f"not reached: {line.symbol} {frame}")
                continue
            told.append(ended)
            pages = None if pages is None else pages - used
    return told


def deep_main(home: Path, now: datetime, wanted: Sequence[str]) -> int:
    """`deep FRAME YEAR [PAGES]`: the deep lines' frame (5m or 1m) walked back to the year; each
    line's ending is printed. Not in a desk round (exit 1, nothing sent)."""
    frame, year = wanted[0], int(wanted[1])
    try:
        if not history.quiet(now):
            raise history.Busy("a desk round runs: history is not asked now")
        listed = listing.kept(home / "desk", now, DEEP_LINES, paper.Door(history.CLIENT))
        units = {s: one.magnifier for s, one in listed.items() if isinstance(one, listing.Listing)}
        told = deep(home / bars.LIVE, [x for x in DEEP_LINES if x.symbol in units], units, frame,
            year, now, clocks.sleep, int(wanted[2]) if len(wanted) > 2 else None)  # fmt: skip
    except history.Busy as busy:
        sys.stderr.write(f"{busy}\n")
        return 1
    sys.stdout.writelines(f"{t}\n" for t in told)
    return 0


PAPER_FIFTY = 50  #: the paper tickers wanted of each venue (RB-1128)


def _priced(
    page: Page, line: Line, one: listing.Listing | listing.Unlisted, day: date
) -> history.Got | str:
    """The line's recent daily bars as the broker gives them, or why it proves no price."""
    if isinstance(one, listing.Unlisted):
        return one.reason
    try:
        got = page(line, "1d", day)
    except TimeoutError as silent:
        return f"unheard, {silent}"
    if isinstance(got, Refused):
        return got.reason
    return got or "the broker gave no daily price"


def proven_main(home: Path, now: datetime) -> int:
    """`paper`: a daily price asked of the broker for each polled line, what it answers kept; each
    line not proven is named with why, then each venue's proven lines (PAPER_FIFTY at most) and how
    far short it is. In a desk round, or with the gateway down, exit 1: nothing is counted."""
    proven: dict[str, list[str]] = {"LSE": [], "US": []}
    try:
        if not history.quiet(now):
            raise history.Busy("a desk round runs: history is not asked now")
        listed = listing.kept(home / "desk", now, POLLED_LINES, paper.Door(history.CLIENT))
        units = {s: one.magnifier for s, one in listed.items() if isinstance(one, listing.Listing)}
        page = history_pace.asker(now, clocks.sleep, clocks.monotonic)
        keep = keeper(home / bars.LIVE, units)
        for line in POLLED_LINES:
            one, side = listed[line.symbol], proven[line.venue]
            if len(side) == PAPER_FIFTY:
                continue
            got = _priced(page, line, one, now.date())
            if isinstance(got, str):
                sys.stdout.write(f"{line.symbol}: {got}\n")
                continue
            keep(line, "1d", got)
            side.append(line.symbol)
    except (history.Busy, ConnectionRefusedError) as stopped:
        sys.stderr.write(f"FAULT the paper lines are not proven: {stopped}\n")
        return 1
    for venue, side in proven.items():
        sys.stdout.write(
            f"{venue}: {len(side)} of {PAPER_FIFTY} proven, {PAPER_FIFTY - len(side)} short: "
            f"{', '.join(side) or 'none'}\n"
        )
    return 0


def main(home: Path, now: datetime, wanted: Sequence[str]) -> int:
    """THE COMMAND: `[ASKS]` (LIMIT unless said) of the asks not yet held are made of the broker
    and written; says how many were made, and names each line listed with no unit as a FAULT.
    Not in a desk round (exit 1, nothing sent)."""
    if wanted[:1] == ["deep"]:
        return deep_main(home, now, wanted[1:])
    if wanted[:1] == ["paper"]:
        return proven_main(home, now)
    path, limit = home / bars.LIVE, int(wanted[0]) if wanted else LIMIT
    ends = clocks.monotonic() + PASS_SECONDS  # the job's one deadline, read as it starts
    try:
        if not history.quiet(now):  # the gateway is not dialled, even for the units, in a round
            raise history.Busy("a desk round runs: history is not asked now")
        listed = listing.kept(home / "desk", now, POLLED_LINES, paper.Door(history.CLIENT))
        units = {s: one.magnifier for s, one in listed.items() if isinstance(one, listing.Listing)}
        lines = [line for line in POLLED_LINES if line.symbol in units]
        unlisted = [f"{u.line.symbol}: {u.reason}" for u in listed.values()
                    if isinstance(u, listing.Unlisted)]  # fmt: skip
        rests = backfill.cells_empty(path, backfill.PULL_SOURCES, now.date())
        asks = [a for a in history.plan(lines, held(path, lines))
                if (a[0].symbol, a[1]) not in rests]  # fmt: skip
        made = history.run(asks, keeper(path, units), now.date(), now, limit=limit,
                           clock=clocks.monotonic, ends=ends) if asks else 0  # fmt: skip
        rolled, faults = green(path, lines, now, max(ends - clocks.monotonic(), 0.0))
        deeper = deep_pass(path, lines, units, ("1m", "5m"), now, clocks.sleep,
                           clock=clocks.monotonic, ends=ends)  # fmt: skip
    except history.Busy as busy:
        sys.stderr.write(f"{busy}\n")
        return 1
    except ConnectionRefusedError as down:  # nothing listens at the gateway: no ask can be made
        left = len(history.plan(POLLED_LINES, held(path, POLLED_LINES)))
        sys.stderr.write(f"FAULT the gateway is down ({down}): {left} cells left untouched\n")
        return 0
    sys.stderr.writelines(f"FAULT {f}\n" for f in unlisted + faults)
    resting = sorted(f"{x.symbol}/{f}" for x, f in history.plan(lines, held(path, lines))
                     if (x.symbol, f) in rests)  # fmt: skip
    why = f"; {len(resting)} cells rest today, every source answered none: {', '.join(resting)}"
    sys.stdout.write(
        f"{made} asks made, {len(asks) - made} to go, {rolled} rolled{why if resting else ''}\n"
    )
    sys.stdout.writelines(f"{t}\n" for t in deeper)
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC), sys.argv[1:]))
