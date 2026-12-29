"""keeper - THE STORE'S KEEPER: `python -m desk.keeper` does whatever the store is owed, and ends.

THE DAILY BARS of a venue's lines, cleaned by the one store, at the first call before any open and
once its session is settled (`target`): IBKR first, ROOM lines a call (`history.daily`); the archive
fills the rest, each newest bar named by its source, a differing close recorded, the broker's held.

THE FIVE-MINUTE ROUND is IBKR's alone (`live`); THE REFERENCE SERIES are kept daily after the US
close. A venue with no line answered or a line staler than its last session (`stale`) is a miss."""

from __future__ import annotations

import hashlib
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import TypeVar

from desk import (
    archive,
    bars,
    carry,
    fallbacks,
    history,
    history_write,
    keeper_live,
    keeper_receipt,
    live,
    store,
    venues,
    weather,
)
from desk.bars import Five
from desk.keeper_rotate import Kept, order
from desk.keeper_rotate import load as _kept
from desk.keeper_rotate import record as _record
from desk.keeper_round import _due, _held
from desk.keeper_round import _kept_in as _kept_in  # re-exported: store_scope tests
from desk.keeper_round import pound_closes as pound_closes  # re-exported: desk.backfill
from desk.lines import ADJUSTED, LINES, POLLED_LINES, POUND, REFERENCE, TRADED, YARDSTICK, Line
from desk.store import Bar, Refused

DAILY, HOT = "daily", bars.LIVE
FEED_SAID = "feed_said.txt"  #: beside the live database: the lines whose stale feed was said
CLASHES_SAID = "clashes_said.txt"  #: beside the live database: each roll-up clash, as said once
RULES = hashlib.sha256(  #: a hash of every desk/store*.py: a record of another is cleaned again
    b"\0".join(
        f.read_bytes().replace(b"\r\n", b"\n")
        for f in sorted(Path(store.__file__).parent.glob("store*.py"))
    )
).hexdigest()
SETTLED = timedelta(minutes=30)
HELD = SETTLED + timedelta(minutes=5 + 4)  #: by this long after the auction the closes are held
LATE = timedelta(minutes=15)  #: a line's five-minute bars are late, and it is parked, after this
TIMELY = timedelta(minutes=7)  #: a line's five-minute feed is named LATE from this far behind
ROOM = 6  #: lines one call asks the broker for, per venue: at its pacing, two venues fit in SPENT
SPENT = 2 * keeper_live.FIVE_ROUND_SECONDS  #: seconds of a call the archive is asked (runner: 240)
DAY = timedelta(days=1)
ANCIENT = partial(archive.fetch, since=archive.REFERENCE_SINCE)  #: the reference series
#: polled tickers by minutes: (floor, ceiling), the floors from the lines asked (pattern 18)
POLLED = {
    5: (len(POLLED_LINES), 10 * len(POLLED_LINES)),
    15: (3 * len(POLLED_LINES), 30 * len(POLLED_LINES)),
    60: (12 * len(POLLED_LINES), 120 * len(POLLED_LINES)),
}


def pace(minutes: int, rate: int, refusals: int) -> int:
    """The next round's tickers: a refusal halves the rate, a clean round adds a quarter."""
    floor, ceiling = POLLED[minutes]
    return max(floor, rate // 2) if refusals else min(ceiling, max(rate + 1, int(rate * 1.25)))


def polled(home: Path, now: datetime, minutes: int, ask: keeper_live.Minutes) -> str:
    """One `--polled <minutes>` run at the kept rate (floor first); keeps pace()'s next rate."""
    kept = home / f"polled_{minutes}.rate"
    rate = int(kept.read_text()) if kept.is_file() else POLLED[minutes][0]  # bounded: one integer
    words, asked, refusals = keeper_live.polled_round(
        home / HOT, POLLED_LINES, now, ask, minutes, rate, SETTLED
    )
    measured = asked == rate or refusals  #: a round short of its rate proved no capacity
    (tmp := kept.with_suffix(".tmp")).write_text(
        str(pace(minutes, rate, refusals) if measured else rate)
    )
    tmp.replace(kept)
    return words


When = TypeVar("When")
Read = TypeVar("Read")
Ask = Callable[[Line, When], Read]
Broker = Callable[[Sequence[Line], date], Mapping[Line, store.Answer]]  #: the first source


class Stale(LookupError):
    """The daily store lacks what was asked: a venue never refreshed, or a session since."""

    def __init__(self, words: str, missing: tuple[date, ...] = ()) -> None:
        super().__init__(words)
        self.missing = missing  #: the venue's sessions since its last ready; none if not a session


def target(venue: str, now: datetime) -> date:
    """The day a venue's bars are readied for: today until its session is settled, else tomorrow."""
    day = now.date()
    trades = venues.sessions(venue, day, day) == (day,)
    return day if trades and now < venues.hours(venue, day).auction + SETTLED else day + DAY


def _short(venue: str, last: Kept, day: date) -> tuple[date, ...]:
    """The sessions before a day the venue's last refresh lacks: each it traded since."""
    return venues.sessions(venue, last.day, day - DAY)


def _refresh(
    hot: Path,
    folder: Path,
    lines: Sequence[Line],
    now: datetime,
    ask: Ask[date, tuple[Bar, ...]],
    idle: bool,
    broker: Broker | None = None,
) -> Kept | None:
    """A venue's daily bars refreshed as far as owed, and the record; None when nothing was owed."""
    readied, last = target(lines[0].venue, now), _kept(folder)
    if last is not None and last.rules != RULES:
        last = None  # kept under other store rules: cleaned again whole, as a first refresh
    same = last is not None and not _short(lines[0].venue, last, readied)
    if idle and same and last and not last.refused and len(last.parked) < len(lines):
        return None
    before = dict(last.parked) if last is not None and same else {}
    asked, tries = _due(last if same else None, lines, now)
    if not asked:
        return None
    answers = archive.gather(asked, readied, ask)
    ordered = order(asked, last.tried if last and same else ())
    first = broker(ordered[:ROOM], readied) if broker else {}  # IBKR first, the yardstick first
    heard = {ln for ln, got in first.items() if isinstance(got, list | tuple)}
    unasked = frozenset(ln.symbol for ln in asked if broker and ln not in heard)
    refused = {ln.symbol for ln, a in answers.items() if isinstance(a, Refused) and ln not in heard}
    given = {line: answer for line, answer in answers.items() if line.symbol not in refused}
    found, notes = _kept_in(hot, given if same else answers, readied, first, last is not None)
    _keep_fallbacks(hot, answers, first)
    parked = {
        symbol: why for symbol, why in before.items() if symbol not in {ln.symbol for ln in given}
    }
    parked |= {line.symbol: line.reason for line in found}
    kept = Kept(
        readied,
        now,
        tries,
        parked,
        frozenset(refused),
        RULES,
        unasked,
        frozenset(ln.symbol for ln in first),
        (*(notes if broker else ()), *_both(answers, first, refused)),
    )
    _record(folder, kept)
    return kept


def _keep_fallbacks(
    hot: Path, answers: Mapping[Line, object], first: Mapping[Line, object]
) -> None:
    """Each line's newest archive day now held from a lower source, though the broker was asked
    for it, kept with the broker's words (RB-1181: no fallback loses the broker's reason)."""
    for line, ibkr in first.items():
        theirs = answers.get(line)
        if not isinstance(theirs, tuple) or not theirs:
            continue
        day = theirs[-1].day
        try:
            source = bars.by_day(hot, line).get(day)
        except (LookupError, FileNotFoundError):  # a line never written holds nothing
            continue
        if source is not None and source != bars.Source.IBKR:
            said = ibkr.reason if isinstance(ibkr, Refused) else "it gave no bar for the day"
            fallbacks.keep(hot, line, day, source, [f"ibkr: {said}"])


def _both(
    answers: Mapping[Line, object], first: Mapping[Line, object], refused: set[str]
) -> tuple[str, ...]:
    """Each line neither source gave, once, in the archive's words and IBKR's own."""
    told = []
    for line, theirs in answers.items():
        if line.symbol in refused and isinstance(theirs, Refused):
            ibkr = first.get(line)
            said = (
                "not asked this call"
                if line not in first
                else ibkr.reason
                if isinstance(ibkr, Refused)
                else "gave no bars"
            )
            told.append(f"{line.symbol}: archive: {theirs.reason}; IBKR: {said}")
    return tuple(told)


def saved(
    home: Path, day: date, lines: Sequence[Line]
) -> tuple[dict[Line, tuple[Bar, ...]], frozenset[str]]:
    """THE PRICE STORE'S DOOR: every line's daily bars before a day, and the symbols parked;
    Stale if a venue's last refresh missed a session."""
    held: dict[Line, tuple[Bar, ...]] = {}
    parked: set[str] = set()
    for line in lines:
        last = _kept(home / DAILY / line.venue)
        missing = () if last is None else _short(line.venue, last, day)
        if last is None or missing:
            had = "never refreshed" if last is None else f"last readied for {last.day}"
            words = f"{line.symbol}: no {line.venue} bars before {day} are held: {had}"
            raise Stale(words, missing)
        try:
            held[line] = tuple(bar for bar in bars.daily(home / HOT, line) if bar.day < day)
        except (LookupError, FileNotFoundError) as e:  # never held, or no round has landed
            raise Stale(f"{line.symbol}: the long database holds no {line.venue} bars: {e}") from e
        parked |= {line.symbol} & set(last.parked)
    return held, frozenset(parked)


def pound(home: Path, day: date) -> Decimal:
    """THE DAY'S POUNDS PER DOLLAR from the closes kept (desk.carry's rule); Stale if none."""
    closes = pound_closes(home / HOT)
    last = venues.sessions("LSE", day - 10 * DAY, day - DAY)[-1:]
    known = {d: r for d in (day, *last) if (r := carry.pounds_per_dollar(closes, d))}
    if (rate := carry.carried(known, day)) is None:
        raise Stale(f"no pound in dollars is held fresh for {day}: {len(closes)} closes kept")
    return rate


def _reference(
    home: Path, now: datetime, ask: Ask[date, tuple[Bar, ...]], series: Sequence[Line]
) -> list[str]:
    """Each reference series kept once the US day has settled, in words; not asked twice a day."""
    day, told = target("US", now), list[str]()
    if day == now.date() or venues.sessions("US", now.date(), now.date()) != (now.date(),):
        return told
    for line in series:
        folder = home / DAILY / line.venue
        mark = folder / "reference" / f"{line.symbol}.kept"
        if mark.is_file() and mark.read_text(encoding="utf-8") == day.isoformat():
            continue
        answer = archive.gather([line], day, ask)[line]
        if isinstance(answer, Refused):
            told.append(f"{line.symbol}: reference series not kept: {answer.reason}")
            continue
        faults = archive.keep_reference(home / HOT, line, answer, only_new=line in TRADED)
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(day.isoformat(), encoding="utf-8")
        told.append(f"{line.symbol}: reference kept before {day}, {len(faults)} faults listed")
    return told


def _ended(hot: Path, line: Line, now: datetime, within: timedelta = LATE) -> list[Five] | None:
    """A line's bars ended within `within` of now; none until its venue has been open for LATE."""
    session = venues.open_at(line.venue, now)
    if session is None or now - session.open < LATE:
        return None
    try:
        held = bars.five(hot, line, session.open, now)  # bars are picked by their start
    except LookupError:  # the store never held a bar of the line: it is missing
        return []
    return [bar for bar in held if now - within < bar.start + live.BAR <= now]


def parked_live(hot: Path, lines: Sequence[Line], now: datetime) -> dict[str, str]:
    """EACH LINE NOT TO BE TRADED NOW, and why: feed late, no ended bar, or bars out of line."""
    parked = {}
    for line in lines:
        if (ended := _ended(hot, line, now)) is None:
            continue
        if not ended and (held := _ended(hot, line, now, DAY)):
            late = (now - (held[-1].start + live.BAR)).seconds // 60
            parked[line.symbol] = f"feed late: newest bar ended {late} minutes ago"
        elif faults := bars.checked(line, ended)[1] if ended else ["no ended bar"]:
            parked[line.symbol] = f"{faults[0]} in the last {LATE.seconds // 60} minutes"
    return parked


def watch(hot: Path, lines: Sequence[Line], now: datetime) -> dict[str, str]:
    """THE FIVE-MINUTE WATCH: each line in its venue's hours, open for LATE, named green under
    TIMELY behind, LATE from TIMELY, BLIND from LATE (parked), MISSING with no ended bar."""
    told = {}
    for line in lines:
        session = venues.open_at(line.venue, now)
        if session is None or now - session.open < LATE:
            continue
        try:
            held = bars.five(hot, line, session.open, now)
        except LookupError:  # the store never held a bar of the line
            held = ()
        ends = [bar.start + live.BAR for bar in held if bar.start + live.BAR <= now]
        if not ends:
            told[line.symbol] = "MISSING: no five-minute bar this session"
            continue
        behind = now - max(ends)
        name = "green" if behind < TIMELY else "LATE" if behind < LATE else "BLIND"
        told[line.symbol] = f"{name}: newest bar ended {behind.seconds // 60} minutes ago"
    for venue in {line.venue for line in lines if line.symbol in told}:
        mine = [told[line.symbol] for line in lines if line.venue == venue and line.symbol in told]
        if len(mine) > 1 and all(said.startswith(("LATE", "BLIND")) for said in mine):
            told[venue] = (
                f"LATE: the whole {venue} feed is delayed; first check the login the paper "
                "account's shared market data is set to, and the broker's error 162"
            )
    return told


def alarms(hot: Path, lines: Sequence[Line], now: datetime) -> list[str]:
    """THE FEED ALARM: a line is said stale once when it turns LATE or MISSING, and well once when
    it turns back; a line outside its venue's hours says nothing and keeps what was said."""
    said = hot.with_name(FEED_SAID)
    kept = said.read_text("utf-8") if said.is_file() else ""  # bounded: one symbol per line
    held = set(kept.split())
    told, seen = [], set(held)
    mine = {line.symbol for line in lines}
    for symbol, words in watch(hot, lines, now).items():
        if symbol not in mine:
            continue  # a whole-venue finding is the same news as its lines
        down = not words.startswith("green")
        if down and symbol not in held:
            told.append(f"{symbol} feed has gone stale: {words}")
            seen.add(symbol)
        elif not down and symbol in held:
            told.append(f"{symbol} feed is well again: {words}")
            seen.discard(symbol)
    if seen != held:
        said.write_text("".join(f"{s}\n" for s in sorted(seen)), "utf-8")
    return told


def stale(hot: Path, lines: Sequence[Line], now: datetime) -> list[str]:
    """EACH LINE STALER THAN ONE SESSION: its newest daily bar precedes its venue's last session."""
    told = []
    for line in lines:
        ready = target(line.venue, now)
        due = venues.sessions(line.venue, ready - 10 * DAY, ready - DAY)[-1:]
        last = (days := _held(hot, line)) and days[-1].day or None  # none held: stale
        if due and (last is None or last < due[0]):
            told.append(f"{line.symbol}: daily bars end {last}, not the {line.venue} {due[0]}")
    return told


def _within(ask: Ask[When, Read], clock: Callable[[], float], ends: float) -> Ask[When, Read]:
    """The question, asked while the call's time lasts."""

    def asking(line: Line, when: When) -> Read:
        if clock() > ends:
            raise TimeoutError(f"the keeper's {SPENT:.0f} seconds were spent before it was asked")
        return ask(line, when)

    return asking


def _told(kept: Kept, mine: Sequence[Line]) -> tuple[str, bool]:
    """A venue's refresh in words, and whether it was a miss."""
    clean, venue = len(mine) - len(kept.parked), mine[0].venue
    words = (
        f"{venue}: daily bars before {kept.day}: {clean} of {len(mine)} lines clean, "
        f"{len(kept.refused)} refused by the archive (asked {kept.tries} times today)"
        f"{''.join('; ' + note for note in kept.notes)}"
    )
    return words, len(mine) in (len(kept.refused), len(kept.parked))


def keep(
    home: Path,
    now: datetime,
    lines: Sequence[Line] = TRADED,
    daily: Ask[date, tuple[Bar, ...]] = archive.fetch,
    five: Ask[datetime, tuple[Five, ...]] | None = None,
    clock: Callable[[], float] = time.monotonic,
    ancient: Ask[date, tuple[Bar, ...]] = ANCIENT,
    series: Sequence[Line] = (*REFERENCE, *ADJUSTED, POUND),
    broker: Broker | None = None,
    back: Ask[datetime, tuple[Five, ...]] = keeper_live.recent,
    every: Sequence[Line] | None = None,
) -> tuple[list[str], list[str]]:
    """WHATEVER IS OWED AT NOW, done once: what was done, in words, and the misses. Daily bars are
    kept for `every` line (default `lines`); the five-minute round, `lines`. A round never rolls
    (O349): `--roll` alone copies the short database to the long one."""
    if now.utcoffset() != timedelta(0):
        raise ValueError(f"{now!r} is not a moment in UTC")
    idle = not any(venues.sessions(venue, now.date(), now.date()) for venue in venues.RULES)
    ends, told = clock() + SPENT, []
    five = live.ibkr(home) if five is None else five
    told += keeper_live.rounds(  # the fast round first, under half the call's time
        home / HOT, lines, now, _within(five, clock, clock() + SPENT / 2), back, SETTLED
    )
    daily_lines = lines if every is None else every
    for venue in sorted({line.venue for line in daily_lines}):
        mine = [line for line in daily_lines if line.venue == venue]
        ask = _within(daily, clock, ends)
        kept = _refresh(home / HOT, home / DAILY / venue, mine, now, ask, idle, broker)
        if kept is not None:
            told.append(_told(kept, mine))
            if YARDSTICK.symbol in kept.parked and YARDSTICK.symbol not in kept.refused:
                why = kept.parked[YARDSTICK.symbol]
                told.append(
                    (f"FIRST-LIGHT FAULT: the yardstick {YARDSTICK.symbol} is parked: {why}", True)
                )
    again = _within(ancient, clock, ends)
    spoken = [words for words, _ in told] + _reference(home, now, again, series)
    return spoken, [words for words, miss in told if miss]


def rolled(hot: Path, lines: Sequence[Line], now: datetime) -> list[str]:
    """THE ROLL-UP ROUND: each line's held five-minute bars built into 15m, 30m, 1h and 4h bars and
    its daily bars into weekly ones, through the one writer, marked rollup:<from>; a partial span
    writes nothing, a round that built nothing says nothing. Twice: 30m of pass one feed 1h, 4h."""
    long = bars.files(hot)[bars.DAILY]
    if not (hot.is_file() and long.is_file()):
        return []
    since = history_write.recent(now)  # the whole history is rolled and judged nightly (quality)
    landed = sum(history_write.roll(hot, line, now, since) for line in lines for _ in range(2))
    found = [f"FAULT {f}" for line in lines for f in history_write.clashes(hot, line, now, since)]
    said = hot.with_name(CLASHES_SAID)  # a clash is said once: the held bar stays as it stood
    seen = said.read_text("utf-8").splitlines() if said.is_file() else []  # bounded: its reach
    live = [s for s in seen if s.split()[3] >= f"{since:%Y-%m-%d}"]  # older than the reach: gone
    known = set(live)
    faults = [f for f in found if f not in known]
    if faults or len(live) < len(seen):
        said.write_text("".join(f"{f}\n" for f in live + faults), "utf-8")
    return faults + [
        f"roll-up: {landed} coarser bars built from the five-minute and daily bars"
    ] * bool(landed)


def _weathered(home: Path) -> tuple[str, bool]:
    """The roll's weather step, said: the index's daily bars unheld means none to record, said."""
    index = next(line for line in LINES if line.symbol == weather.INDEX)
    try:
        bars.daily(home / HOT, index)
    except LookupError:
        return f"weather: no {weather.INDEX} daily bars held, none recorded", False
    try:
        weather.main(home)
    except (ValueError, KeyError, OSError) as why:  # told as a miss: the roll's copying stands
        return f"weather: the command failed, nothing recorded: {why!r}", True
    return "weather: recorded the market weather of every day not yet held", False


def _fed(hot: Path, now: datetime) -> list[str]:
    """The traded lines' feed by line, with the once-only alarm; a shut market says nothing."""
    if not (fed := watch(hot, TRADED, now)):
        return []
    told = "".join(f"; {words}" for words in alarms(hot, TRADED, now))
    return [f"five-minute feed, by line: {fed}{told}"]


def main(home: Path, now: datetime, args: Sequence[str] = (), broker: Broker | None = None) -> int:
    """THE COMMAND: what was done, a line each; a miss on stderr, exit 1. `--live`: one-minute bars;
    `--stream`: US trades held; `--polled 5|15|60`: a ramped round; `--roll`: live to long db."""
    missed: list[str] = []
    if args == ["--roll"]:
        done = [keeper_live.roll(home / HOT)]
        said, failed = _weathered(home)
        done.append(said)
        missed += [said] * failed
    elif args == ["--live"]:
        ask = live.minutes(home, home / HOT)
        words, missed = keeper_live.minute_round(home / HOT, TRADED, now, ask)
        done = [words, *_fed(home / HOT, now)]
    elif args == ["--stream"]:
        done = [keeper_live.resident(home, home / HOT, now)]
    elif len(args) == 2 and args[0] == "--polled":
        minutes = int(args[1])
        ask = live.minutes(home, home / HOT, clients=live.POLLED_CLIENTS[minutes])
        done = [polled(home, now, minutes, ask)]
    else:
        done, missed = keep(
            home, now, TRADED, broker=broker or history.daily(now, home=home), every=POLLED_LINES
        )
        done += rolled(home / HOT, TRADED, now)
        if stopped := parked_live(home / HOT, TRADED, now):
            done.append(f"parked live, not traded: {stopped}")
        done += _fed(home / HOT, now)
        studied = [line for line in POLLED_LINES if line not in TRADED]
        missed += [f"stale: {words}" for words in stale(home / HOT, TRADED, now)]
        done += [f"stale, not traded: {words}" for words in stale(home / HOT, studied, now)]
    if done or missed:
        keeper_receipt.write(
            home, now, done, missed, keeper_receipt.newest(home / HOT, POLLED_LINES)
        )
    sys.stdout.write("".join(f"{line}\n" for line in done))
    sys.stderr.write("".join(f"MISSED: {line}\n" for line in missed))
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC), sys.argv[1:]))
