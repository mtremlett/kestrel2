"""history_write - THE BROKER'S PULLED BARS LET INTO THE DATABASE: what desk.history.pull gives
for one line in one timeframe is written, under the source IBKR, through the one writer
(desk.bars) in a round of its own, so a pull stopped anywhere has kept every answer it was
given. A refused line adds nothing. A bar off its timeframe's marks is refused loudly (the
bars are not yet re-aligned to the venue's session: left to a later step)."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

from desk import bars, history, listing, paper, rollup, venues
from desk.history import Ask, Got
from desk.lines import LINES, Line
from desk.rollup import Candle
from desk.spans import EPOCH, SPANS, Five, Timed
from desk.store import Bar

Keep = Callable[[Line, str, Got], int]
LIMIT = 50  #: asks in one run: at the pacing, inside the broker's 60 in ten minutes


def _timed(frame: str, one: Bar | Candle) -> Timed:
    """A pulled bar as the store's bar of the timeframe: a day's bar starts at its midnight UTC."""
    if isinstance(one, Bar):
        start = datetime.combine(one.day, time(), UTC)
        return Timed(frame, start, one.open, one.high, one.low, one.close, one.volume)
    return Timed(frame, one.start, one.open, one.high, one.low, one.close, one.volume)


def _moment(one: Bar | Candle) -> datetime:
    """The moment a pulled bar is held at: a day's bar at its midnight UTC."""
    return datetime.combine(one.day, time(), UTC) if isinstance(one, Bar) else one.start


def keeper(path: Path, units: Mapping[str, int], reach: dict[str, datetime] | None = None) -> Keep:
    """The `keep` a pull takes: each answer written to the store at path as it comes, noting in
    `reach` (by symbol) the earliest moment it brought, for the roll-up to start there; its prices
    turned into the line's currency by the unit the broker lists the line in (units, by symbol;
    history.scaled), saying how many bars landed (none for a refusal). A line with no unit
    is a KeyError: its prices are not guessed."""

    def keep(line: Line, frame: str, got: Got) -> int:
        if not isinstance(got, tuple):
            return 0
        got = tuple(history.scaled(b, units[line.symbol]) for b in got)
        if reach is not None and got:
            first = min(_moment(b) for b in got)
            reach[line.symbol] = min(first, reach.get(line.symbol, first))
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
            return [Candle(datetime.combine(b.day, time(), UTC), b.open, b.high, b.low, b.close,
                           b.volume, "ibkr") for b in bars.daily(path, line)
                    if b.day >= since.date()]  # fmt: skip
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
    made = {f: built(line.venue, halves, f) for f in HOURLY}
    made |= {f: rollup.rollup(line.venue, ones, f, "1m") for f in (*FROM_ONE, "5m")}
    made |= {f: rollup.rollup(line.venue, fives, f, "5m") for f in FROM_FIVE}
    return {**made, "1wk": rollup.weekly(line.venue, days)}


def roll(path: Path, line: Line, now: datetime, since: datetime = EPOCH) -> int:
    """Build the line's 1h, 4h and weekly bars from the 30-minute and daily bars the database
    holds from since and add them: a bar already held, pulled or not, stays. Says how many
    landed."""
    made = _made(path, line, now, since)
    landed = 0
    for source, frames in (
        (bars.Source.ROLLUP_1M, FROM_ONE),
        (bars.Source.ROLLUP_5M, FROM_FIVE),
        (bars.Source.ROLLUP_30M, HOURLY),
        (bars.Source.ROLLUP_1D, ("1wk",)),
    ):
        with bars.writing(path, source) as round_:
            landed += sum(round_.timed(line, f, (_timed(f, c) for c in made[f])) for f in frames)
    with bars.writing(path, bars.Source.ROLLUP_1M) as round_:
        landed += round_.five(line, (Five(c.start, c.open, c.high, c.low, c.close, c.volume)
                                     for c in made["5m"]))  # fmt: skip
    return landed


def clashes(path: Path, line: Line, now: datetime, since: datetime = EPOCH) -> list[str]:
    """A fault for each bar built from since that a bar already held for its moment does not
    match in open, high, low or close (a pulled bar stays; the disagreement is recorded)."""
    faults = []
    for frame, candles in _made(path, line, now, since).items():
        try:
            got = bars.five(path, line, since, now) if frame == "5m" else bars.timed(
                path, line, frame, since, now)  # fmt: skip
        except LookupError:  # the store never held this span: no held bar to differ from
            continue
        have = {b.start: b for b in got}
        for c in candles:
            one = have.get(c.start)
            if one and (one.open, one.high, one.low, one.close) != (c.open, c.high, c.low, c.close):
                faults.append(
                    f"{line.symbol} {frame} {c.start:%Y-%m-%d %H:%M}: rolled and held differ"
                )
    return faults


def settle(
    path: Path, lines: Iterable[Line], now: datetime, reach: Mapping[str, datetime]
) -> tuple[list[str], int]:
    """The pull's roll-up, each line from its round's reach (`recent`) or the earliest bar the pull
    brought it, never the whole history: a round holds the store only for what can have changed,
    so the keeper's rounds are not kept waiting beside it. The clashes found, the bars landed."""
    faults, landed = [], 0
    for line in lines:
        since = min(recent(now), reach.get(line.symbol, recent(now)))
        faults += clashes(path, line, now, since)
        landed += roll(path, line, now, since)
    return faults, landed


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


def main(home: Path, now: datetime, wanted: Sequence[str]) -> int:
    """THE COMMAND: `[ASKS]` (LIMIT unless said) of the asks not yet held are made of the broker
    and written; says how many were made. Not in a desk round (exit 1, nothing sent)."""
    path, limit = home / bars.LIVE, int(wanted[0]) if wanted else LIMIT
    try:
        if not history.quiet(now):  # the gateway is not dialled, even for the units, in a round
            raise history.Busy("a desk round runs: history is not asked now")
        listed = listing.kept(home, now, LINES, paper.Door(history.CLIENT))
        units = {s: one.magnifier for s, one in listed.items() if isinstance(one, listing.Listing)}
        lines = [line for line in LINES if line.symbol in units]  # else its unit is unknown
        asks = history.plan(lines, held(path, lines))
        reach: dict[str, datetime] = {}
        made = history.run(asks, keeper(path, units, reach), now.date(), now, limit=limit)
        faults, rolled = settle(path, lines, now, reach)
    except history.Busy as busy:
        sys.stderr.write(f"{busy}\n")
        return 1
    sys.stderr.writelines(f"FAULT {f}\n" for f in faults)
    sys.stdout.write(f"{made} asks made, {len(asks) - made} to go, {rolled} rolled\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC), sys.argv[1:]))
