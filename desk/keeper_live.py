"""keeper_live - THE LIVE DAY'S PART OF THE KEEPER: a venue's five-minute round taken from IBKR's
paper gateway into the short database, and the archive's bars of the days before it, backfilled.
desk.keeper calls it in each venue's hours; the words it returns are the keeper's."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections.abc import Callable, Sequence
from contextlib import closing, suppress
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, BinaryIO, TypeVar

from desk import archive, bars, bars_units, listing, live, paper, rollup, venues
from desk.bars import Five
from desk.lines import POLLED_LINES, YARDSTICK, Line
from desk.spans import EPOCH, Timed
from desk.store import Refused

RECENT = timedelta(days=7)  #: how far back a five-minute round asks: the week kept hot
Ask = Callable[[Line, datetime], tuple[Five, ...]]
Bars = TypeVar("Bars", Five, Timed)  #: what a line's request answers with
MINUTES = live.MINUTES  #: the span of the live keeper's bars: the one-minute bars
PER_RUN = 2  #: lines asked each minute: twenty lines, each once in ten, inside IBKR's pacing
MINUTE_ROUND_SECONDS = 45.0  #: the one-minute round's wait: inside the job's 55 s
FIVE_ROUND_SECONDS = 75.0  #: a venue's five-minute wait: half the keeper's call
ROUND_ASK_SECONDS = 20.0  #: an intraday round's wait, then stops move (90% come in 6 s)
POLLED_ROUND_SECONDS = 1500.0  #: a polled round's wait: inside the runner's 1800 s
UNANSWERED = "IBKR history unanswered within"  #: how a line the deadline cut off is refused
LATE = timedelta(minutes=2)  #: how stale a due line's newest bar may be
NO_TRADE = "query returned no data"  #: the broker's words for a line with no bar in the minutes
Minutes = Callable[[Line, datetime], tuple[Timed, ...]]
Wait = Callable[[Sequence[threading.Thread], float | None], None]  #: how a round waits for workers


def wall(workers: Sequence[threading.Thread], seconds: float | None) -> None:
    """The default wait: every worker joined, together for at most `seconds` of the wall."""
    end = None if seconds is None else time.monotonic() + seconds
    for worker in workers:
        worker.join(None if end is None else max(0.0, end - time.monotonic()))


NONE = live.Untradeable.__name__ + ":"  #: how a refusal begins for a line the broker cannot define
STREAMS = 90  #: lines streamed live at once: inside IBKR's 100 market-data lines, ten kept spare
Quote = tuple[datetime, Decimal, int]  #: a trade: moment, price (the line's own unit), size
STRAGGLE = timedelta(seconds=5)  #: how long after its end a minute waits for its late trades
SESSION_SECONDS = 18 * 3600.0  #: the resident stream's limit: a US session and margins
Stream = Callable[[Line, datetime], tuple[Quote, ...]]  #: a line's streamed trades from a moment on


def recent(line: Line, now: datetime) -> tuple[Five, ...]:
    """The archive's five-minute bars of the last week, asked of it for the backfill."""
    return archive.fetch_five(line, now, RECENT)


def streamed(hot: Path, line: Line, now: datetime) -> tuple[Timed, ...]:
    """A US line's streamed one-minute bars of today's session, kept readable after the close."""
    day = now.astimezone(UTC).date()
    held = venues.hours("US", day) if venues.sessions("US", day, day) else None
    if line.venue != "US" or held is None or now < held.open:
        return ()
    try:
        return bars.timed(hot, line, MINUTES, held.open, now)
    except (FileNotFoundError, LookupError):  # the store has never held a minute of this line
        return ()


def folded(line: Line, held: Sequence[Timed]) -> tuple[Five, ...]:
    """A line's five-minute bars (whole ones only) folded through `rollup` from its streamed
    one-minute bars: the history farm is not asked."""
    candles = [
        rollup.Candle(b.start, b.open, b.high, b.low, b.close, b.volume, "ibkr") for b in held
    ]
    return tuple(
        Five(c.start, c.open, c.high, c.low, c.close, c.volume)
        for c in rollup.rollup(line.venue, candles, "5m", "1m")
    )


def unfolded(lines: Sequence[Line], now: datetime) -> tuple[list[Line], list[Line]]:
    """The US lines in session with no streamed bar: those to refuse by name, and those still
    waiting for the session's first whole five-minute bar, which the stream lands at the minute
    turn after it ends (owed nothing yet, so no miss)."""
    opened = venues.open_at("US", now)
    if opened is None:
        return [], []
    mine = [ln for ln in lines if ln.venue == "US"]
    return ([], mine) if now < opened.open + live.BAR + live.MINUTE + STRAGGLE else (mine, [])


def _backfilled(hot: Path, mine: Sequence[Line], now: datetime, back: Ask) -> int:
    """The archive's bars of the days before today kept as the backfill's; the lines it refused."""
    old = archive.gather(mine, now, back)
    past = {
        line: answer
        if isinstance(answer, Refused)
        else [b for b in answer if b.start.date() < now.date()]
        for line, answer in old.items()
    }
    bars.keep(hot, past, bars.Source.BACKFILL)
    return sum(isinstance(answer, Refused) for answer in old.values())


def _landed(now: datetime, answers: Sequence[Sequence[Five] | Refused]) -> str:
    """How late the newest bar of any kept answer landed after it ended, in words."""
    ends = [b.start + live.BAR for a in answers if not isinstance(a, Refused) for b in a]
    if not ends:
        return "no bar landed"
    return f"newest bar landed {(now - max(ends)).seconds // 60} minutes after it ended"


def round_(
    hot: Path,
    mine: Sequence[Line],
    now: datetime,
    ask: Ask,
    back: Ask,
    wait: Wait = wall,
) -> tuple[str, bool]:
    """A venue's five-minute round into the fast store, in words, and whether it was a miss. A
    line with streamed minutes today is folded from them; a US line in session with none is
    refused by name; any other is asked of the history."""
    ordered = sorted(mine, key=lambda line: line != YARDSTICK)
    held = {line: streamed(hot, line, now) for line in ordered}
    made: dict[Line, tuple[Five, ...]] = {
        line: fives for line in ordered if (fives := folded(line, held[line]))
    }
    mute, waits = unfolded([ln for ln in ordered if ln not in made], now)
    answers = _answered(
        [ln for ln in ordered if ln not in made and ln not in mute and ln not in waits],
        now,
        ask,
        live.SIDE_BY_SIDE,
        FIVE_ROUND_SECONDS,
        wait,
    )
    answers.update({ln: Refused(f"{ln.symbol}: no streamed minutes this session") for ln in mute})
    refused = sum(isinstance(answer, Refused) for answer in answers.values())
    faults = bars.keep(hot, answers, bars.Source.IBKR)
    faults.update(bars.keep(hot, made, bars.Source.ROLLUP_1M))
    faulted = sum(bool(f) for f in faults.values()) - refused
    gaps = _backfilled(hot, mine, now, back)
    silent = [
        ln.symbol for ln, a in answers.items() if isinstance(a, Refused) and UNANSWERED in a.reason
    ]
    mute_words = f", unanswered: {' '.join(silent)}" if silent else ""
    late = _landed(now, (*answers.values(), *made.values()))
    words = (
        f"{mine[0].venue}: five-minute round: {len(mine) - refused} of {len(mine)} lines "
        f"kept, {faulted} of them with faults listed, {refused} refused by the broker "
        f"({next((a.reason for a in answers.values() if isinstance(a, Refused)), 'none')}"
        f"){mute_words}; "
        f"past days backfilled from the archive for {len(mine) - gaps} of {len(mine)} lines; "
        f"{late}"
    )
    return words, refused == len(mine)


def rounds(
    hot: Path,
    lines: Sequence[Line],
    now: datetime,
    ask: Ask,
    back: Ask,
    settled: timedelta,
    wait: Wait = wall,
) -> list[tuple[str, bool]]:
    """EVERY VENUE'S FIVE-MINUTE ROUND, before any daily ask: the venues in session (or settled
    within `settled` of closing) each taken whole, each waiting FIVE_ROUND_SECONDS for its answers;
    a line unanswered by then is named refused and the rest kept."""
    told = []
    for venue in sorted({line.venue for line in lines}):
        if venues.open_at(venue, now) or venues.open_at(venue, now - settled):
            mine = [ln for ln in lines if ln.venue == venue]
            told.append(round_(hot, mine, now, ask, back, wait))
    return told


def due(lines: Sequence[Line], now: datetime) -> tuple[Line, ...]:
    """The lines asked this minute: the next PER_RUN of the rota of lines whose market is open,
    which turns once a minute (no turn is spent on a shut market)."""
    open_ = [ln for ln in lines if venues.open_at(ln.venue, now)]
    slot = int(now.timestamp()) // 60
    return tuple(open_[(slot * PER_RUN + k) % len(open_)] for k in range(min(PER_RUN, len(open_))))


def _answered(
    mine: Sequence[Line],
    now: datetime,
    ask: Callable[[Line, datetime], tuple[Bars, ...]],
    side: int,
    seconds: float | None,
    wait: Wait = wall,
) -> dict[Line, tuple[Bars, ...] | Refused]:
    """Each line's answer, `side` asked at once (one gateway id each), waiting `seconds` in all
    (none: as long as it takes); a line unanswered by then is refused in words. The workers are
    daemon threads, so an unfinished request never keeps the process from ending."""
    waiting, answers, raised = list(reversed(mine)), {}, []

    def work() -> None:
        while waiting:
            line = waiting.pop()
            try:
                answers[line] = archive.gather([line], now, ask)[line]
            except Exception as fault:
                raised.append(fault)
                raise

    workers = [threading.Thread(target=work, daemon=True) for _ in range(min(side, len(mine)))]
    for worker in workers:
        worker.start()
    wait(workers, seconds)
    if raised:
        raise raised[0]
    return {
        line: answers[line] if line in answers else Refused(f"{UNANSWERED} {seconds} s")
        for line in mine
    }


OWED_MINUTES = "owed_minutes.json"  #: beside the hot store: symbols whose minute failed


def _noted(path: Path) -> Any:
    """A note beside the hot store; none when absent or torn (the next call rewrites it whole)."""
    with suppress(FileNotFoundError, ValueError):
        return json.loads(path.read_text(encoding="utf-8"))  # bounded: a few symbols or venues
    return None


def _owed(hot: Path) -> list[str]:
    """The symbols a call's broker refused or left unanswered, to be asked first next call."""
    return _noted(hot.parent / OWED_MINUTES) or []


def _owe(hot: Path, answers: dict[Line, tuple[Bars, ...] | Refused]) -> None:
    """The owed list: those still owed that were not answered this call, then each line refused
    (a line the round never reached stays owed; one the broker has no definition for is dropped)."""
    refused = {
        ln.symbol
        for ln, a in answers.items()
        if isinstance(a, Refused) and not a.reason.startswith(NONE)
    }
    answered = {ln.symbol for ln in answers} - refused
    owed = [s for s in _owed(hot) if s not in answered and s not in refused]
    owed += sorted(refused)
    hot.parent.mkdir(parents=True, exist_ok=True)
    (hot.parent / OWED_MINUTES).write_text(json.dumps(owed), encoding="utf-8")  # locked: _asked


def _fresh(hot: Path, given: dict[Line, list[Timed]], now: datetime) -> set[str]:
    """Each market's newest minute noted beside the store; the markets with one inside LATE."""
    path = hot.parent / "traded_minutes.json"
    newest = {v: datetime.fromisoformat(t) for v, t in (_noted(path) or {}).items()}
    for line, minutes in given.items():
        for bar in minutes:
            newest[line.venue] = max(bar.start, newest.get(line.venue, bar.start))
    path.write_text(json.dumps({v: t.isoformat() for v, t in newest.items()}), encoding="utf-8")
    return {v for v, t in newest.items() if now - t - live.MINUTE <= LATE}


def _untraded(
    answers: dict[Line, tuple[Bars, ...] | Refused], fresh: set[str], quiet: list[str] | None
) -> set[Line]:
    """The lines the broker has no data for while their market still gives minutes: each named
    in `quiet` as no trade and made an empty answer, so it is not owed. None named: none."""
    if quiet is None:
        return set()
    down = {ln: a.reason for ln, a in answers.items() if isinstance(a, Refused)}
    silent = {ln for ln, why in down.items() if ln.venue in fresh and NO_TRADE in why}
    quiet += sorted(line.symbol for line in silent)
    answers |= dict.fromkeys(silent, ())
    return silent


def _asked(
    hot: Path,
    mine: Sequence[Line],
    now: datetime,
    ask: Minutes,
    side: int = 1,
    seconds: float | None = None,
    wait: Wait = wall,
    quiet: list[str] | None = None,
) -> tuple[list[str], list[str]]:
    """The lines asked for their one-minute bars and kept as IBKR's; each one refused, or whose
    newest bar is later than LATE, in words; and apart, each the broker has no definition for.
    Given `quiet`, a line not traded (`_untraded`) is named there and is neither stale nor owed."""
    with bars.writing(hot, bars.Source.IBKR) as started:  # a line with no history is started
        for line in mine:
            started.timed(line, MINUTES, ())
    answers = _answered(mine, now, ask, side, seconds, wait)
    judged, stale = bars_units.alone(answers)
    with bars.writing(hot, bars.Source.IBKR) as kept:
        for line, minutes in judged.items():
            kept.timed(line, MINUTES, minutes)
        silent = _untraded(answers, _fresh(hot, judged, now), quiet)
        if answers:  # under the store's one write lock: two jobs' notes never cross
            _owe(hot, answers)
    none: list[str] = []
    for line, answer in answers.items():
        if isinstance(answer, Refused) and answer.reason.startswith(NONE):
            none.append(line.symbol)
        elif isinstance(answer, Refused):
            stale.append(f"{line.symbol}: {answer.reason}")
        elif line not in silent and _missed(judged[line], now):
            stale.append(f"{line.symbol}: no bar within {LATE.seconds // 60} minutes")
    return stale, none


def _missed(answer: Sequence[Timed], now: datetime) -> bool:
    """Whether a clean answer is a missed bar: none, or newest later than LATE and not quiet."""
    if not answer or now - max(b.start for b in answer) - live.MINUTE <= LATE:
        return not answer
    return not _thin(answer)


def _thin(answer: Sequence[Timed]) -> bool:
    """Whether its held minutes are two or more, spaced LATE or more on average: quiet."""
    starts = sorted(b.start for b in answer)
    return len(starts) >= 2 and (starts[-1] - starts[0]) / (len(starts) - 1) >= LATE


def minute_round(
    hot: Path, lines: Sequence[Line], now: datetime, ask: Minutes, wait: Wait = wall
) -> tuple[str, list[str]]:
    """One run of `--live`: the due lines in session asked for their one-minute bars, kept as
    IBKR's; the words, and each line whose newest bar is later than LATE or was refused."""
    owed = [line for s in _owed(hot)[:PER_RUN] for line in lines if line.symbol == s]
    asked = dict.fromkeys(owed + list(due(lines, now)))  # owed lines first, then the rota's
    mine = [line for line in asked if venues.open_at(line.venue, now)]
    quiet: list[str] = []
    side = len(live.MINUTE_CLIENTS)
    stale, none = _asked(hot, mine, now, ask, side, MINUTE_ROUND_SECONDS, wait, quiet)
    paced = sum("pacing" in words.lower() for words in stale)
    untradeable = f", untradeable: {' '.join(none)}" if none else ""
    untraded = f", no trade: {' '.join(quiet)}" if quiet else ""
    return (
        f"live: one-minute bars asked for {len(mine)} lines, {len(stale)} stale, "
        f"pacing {paced}{untradeable}{untraded}",
        stale,
    )


def asked_for_round(
    hot: Path,
    owed: Callable[[datetime], list[Line]],
    ask: Minutes,
    clock: Callable[[], datetime],
    pause: Callable[[float], object] = time.sleep,
    wait: Wait = wall,
) -> tuple[datetime, list[str]]:
    """THE BARS AN INTRADAY ROUND IS ABOUT TO DECIDE ON (RB-371): the lines owed one asked now for
    their one-minute bars, kept as IBKR's, and their whole five-minute bars folded from them, so a
    round never waits on the keeper's own clock. A bar that ended under STRAGGLE ago is let settle
    first. Given back: the moment the asking ended, which the round is judged at (a bar the wait
    made old is not fresh), and each line not given, in words; a locked store is words too."""
    at = clock()
    if not (lines := owed(at)):
        return at, []
    if (early := STRAGGLE - (at - EPOCH) % live.BAR) > timedelta(0):
        pause(early.total_seconds())
        at = clock()
    try:
        side = len(live.INTRADAY_CLIENTS)
        told, none = _asked(hot, lines, at, ask, side, ROUND_ASK_SECONDS, wait)
        told += [f"{symbol}: the broker has no definition for it" for symbol in none]
        made = {}
        for line in lines:
            if opened := venues.open_at(line.venue, at):
                made[line] = folded(line, bars.timed(hot, line, MINUTES, opened.open, at))
        with bars.writing(hot, bars.Source.ROLLUP_1M) as kept:
            for line, fives in made.items():
                kept.five(line, fives)  # a moment the broker's own bar holds stays the broker's
    except (sqlite3.Error, bars.NoRound) as why:  # the round's stops are still to be moved
        told = [f"{type(why).__name__}: {why}"]
    return clock(), told


def polled_round(
    hot: Path,
    lines: Sequence[Line],
    now: datetime,
    ask: Minutes,
    minutes: int,
    rate: int,
    settled: timedelta,
    wait: Wait = wall,
) -> tuple[str, int, int]:
    """One polled round of the `minutes` interval: the next `rate` lines of its rota, those in
    session or closed within `settled` (so a blip's last minutes are filled), asked once each for
    their one-minute bars; the words, the requests made and the pacing refusals among them,
    which the keeper feeds to keeper.pace for the next rate."""
    slot = int(now.timestamp()) // (60 * minutes)
    rota = [lines[(slot * rate + k) % len(lines)] for k in range(min(rate, len(lines)))]
    mine = [
        line
        for line in rota
        if venues.open_at(line.venue, now) or venues.open_at(line.venue, now - settled)
    ]
    clients = len(live.POLLED_CLIENTS[minutes])
    stale, _ = _asked(hot, mine, now, ask, clients, POLLED_ROUND_SECONDS, wait)
    refusals = sum("pacing" in words.lower() for words in stale)
    words = (
        f"polled {minutes}-minute round: {len(mine)} requests, {len(stale)} stale, "
        f"{refusals} pacing refusals, rate {rate}"
    )
    return words, len(mine), refusals


def built(line: Line, quotes: Sequence[Quote], now: datetime) -> tuple[Timed, ...]:
    """A line's one-minute bars built from its streamed trades: each minute ended STRAGGLE ago and
    inside its venue's session (as live.minutes keeps one), its first, highest, lowest and last
    price and summed size, oldest first; the forming minute, or one out of session, is not kept."""
    minutes: dict[datetime, list[Quote]] = {}
    for quote in sorted(quotes, key=lambda q: q[0]):  # stable: equal moments keep their order
        start = quote[0].replace(second=0, microsecond=0)
        session = venues.open_at(line.venue, start)
        if start + live.MINUTE + STRAGGLE <= now and session and start < session.close:
            minutes.setdefault(start, []).append(quote)
    return tuple(
        Timed(
            MINUTES,
            start,
            q[0][1],
            max(t[1] for t in q),
            min(t[1] for t in q),
            q[-1][1],
            sum(t[2] for t in q),
        )
        for start, q in minutes.items()
    )


def streamed_round(
    hot: Path, lines: Sequence[Line], now: datetime, stream: Stream
) -> tuple[str, int, int]:
    """One minute of the live streams: the first STREAMS lines in session (or whose last minute
    is still settling: New York has no closing auction to wait in), each asked for its
    trades from its newest kept minute's end (all it holds if none), so a forming minute's trades
    are asked again when it has ended, never lost; built into ended one-minute bars kept as IBKR's.
    The words (naming how many in session were not streamed), the streams and the pacing refusals
    among them, which keeper.pace reads as a polled round's (a refusal halves)."""
    settled = now - live.MINUTE - STRAGGLE
    session = [
        ln for ln in lines if venues.open_at(ln.venue, now) or venues.open_at(ln.venue, settled)
    ]
    mine = session[:STREAMS]

    def ask(line: Line, when: datetime) -> tuple[Timed, ...]:
        held = bars.newest(hot, line, MINUTES)
        since = EPOCH + timedelta(seconds=held[0]) + live.MINUTE if held else EPOCH
        return built(line, stream(line, since), when)

    stale, _ = _asked(hot, mine, now, ask)
    refusals = sum("pacing" in words.lower() for words in stale)
    words = (
        f"streamed: {len(mine)} lines, {len(session) - len(mine)} in session not streamed "
        f"(over {STREAMS}), {len(stale)} stale, {refusals} pacing refusals"
    )
    return words, len(mine), refusals


class Tape:
    """THE TRADES HELD IN MEMORY: each line's streamed trades, read off the gateway's ticks."""

    def __init__(self, found: dict[Line, listing.Listing]) -> None:
        self.by_id = {str(n): (line, one) for n, (line, one) in enumerate(found.items(), 1)}
        self.held: dict[str, list[Quote]] = {}
        self.again = False

    def stop(self, send: paper.Send) -> None:
        """Every line's trades stopped, each under its own number."""
        for number in self.by_id:
            send(paper.message(paper.STOP_TRADES, 1, number))

    def ask(self, send: paper.Send) -> None:
        """Every line's trades asked, each under its own number."""
        for number, (line, one) in self.by_id.items():
            asked = paper._asked(line, one.contract, one.exchange)
            send(paper.message(paper.ASK_TRADES, 11, number, *asked, 0, paper.RT_TRADES, 0, 0, ""))

    def take(self, fields: list[str]) -> None:
        """One message of the gateway: a trade tick is held, news of the feeds passed over, any
        other message refused in the door's words."""
        if (
            fields[:1] == [paper.NEWS]
            and len(fields) > 4
            and (paper.ANSWERS.get(fields[3]) is paper.Kind.LINK_BACK)
        ):  # a farm broke and came back: its streams may be gone, so every line is asked again
            self.again = True
        elif fields and fields[0] != paper.TICK_STRING and fields[0] not in paper.TICKS:
            paper.other(fields)
        elif fields[3:4] == [paper.RT_VOLUME]:
            if len(fields) != 5:
                raise ValueError(f"a trade tick of a shape the desk does not read: {fields}")
            line, one = self.by_id[fields[2]]
            if (trade := paper._trade(fields[4])) is not None:
                quote = (trade[0], trade[1] / one.magnifier, trade[2])
                self.held.setdefault(line.symbol, []).append(quote)

    def since(self, line: Line, moment: datetime) -> tuple[Quote, ...]:
        """The line's trades from a moment on; the older ones are dropped."""
        self.held[line.symbol] = [q for q in self.held.get(line.symbol, ()) if q[0] >= moment]
        return tuple(self.held[line.symbol])


def hold(
    hot: Path,
    found: dict[Line, listing.Listing],
    clock: Callable[[], datetime],
    over: Callable[[datetime], bool],
) -> tuple[int, list[str]]:
    """THE RESIDENT STREAM: one conversation as the stream's own client (live.STREAM_CLIENT)
    asks every trade of each listed line (RTVolume, read-only) and holds them in memory; each
    time the clock reaches a new minute `streamed_round` keeps the ended ones as one-minute
    bars, until `over(now)`; the streams are stopped and the rounds kept given, with each minute
    the store refused (`bars.NoRound`, its holder named) in words: its trades stay in the tape, and
    the next round asks from the newest kept minute's end, so keeps them. A quiet gateway is no
    fault (a step's wait ends); a hung-up or odd one is, and ends the process."""
    tape, refused = Tape(found), []

    def talk(wire: BinaryIO, send: paper.Send) -> int:
        paper.start(wire, send, paper.Door(live.STREAM_CLIENT))
        tape.ask(send)
        rounds, minute = 0, clock().replace(second=0, microsecond=0)
        while not over(now := clock()):
            with suppress(TimeoutError):  # reason: a quiet gateway; the minute may have turned
                tape.take(paper.receive(wire))
            if tape.again:  # the trades held stay; the lines are stopped and asked afresh
                tape.again = False
                tape.stop(send)
                tape.ask(send)
            if (this := now.replace(second=0, microsecond=0)) > minute:
                minute = this
                try:
                    streamed_round(hot, list(found), now, tape.since)
                except bars.NoRound as busy:  # a locked store costs this minute's write, no more
                    refused.append(f"{this:%H:%M} {busy}")
                else:
                    rounds += 1
        tape.stop(send)
        return rounds

    return paper.dial(paper.Slow(talk, SESSION_SECONDS), seconds=live.QUIET), refused


def resident(home: Path, hot: Path, now: datetime) -> str:
    """`keeper --stream`: the US lines the broker lists, held as streams until New York's last
    minute has settled; in words. Out of session it holds nothing and ends at once."""
    us = [line for line in POLLED_LINES if line.venue == "US"]
    listed = listing.kept(home, now, us, paper.Door(live.STREAM_CLIENT))
    found = {line: one for line in us if isinstance(one := listed[line.symbol], listing.Listing)}

    def over(at: datetime) -> bool:
        return not (venues.open_at("US", at) or venues.open_at("US", at - live.MINUTE - STRAGGLE))

    rounds, refused = (
        hold(hot, found, lambda: datetime.now(UTC), over) if not over(now) else (0, [])
    )
    told = f"; {len(refused)} minutes refused by the store: {'; '.join(refused)}" if refused else ""
    return f"stream: {len(found)} of {len(us)} US lines held, {rounds} minutes kept{told}"


NEW = (  #: each changed day's bars from a moment on that the long one lacks, every span the short
    # database holds; CROSS JOIN fixes the order: each changed day's bars searched by key, never
    # a scan (4 Dec), and never a day at the stamp the long one rolled (#3602)
    "SELECT b.* FROM hot.changed c CROSS JOIN hot.bar b ON b.venue = c.venue"
    " AND b.symbol = c.symbol AND b.span = c.span AND b.at >= c.day * 86400"
    " AND b.at < c.day * 86400 + 86400 AND b.at >= ?1 WHERE c.day >= ?1 / 86400 AND"
    " NOT EXISTS (SELECT 1 FROM main.rolled r WHERE r.venue = c.venue AND r.symbol = c.symbol"
    " AND r.span = c.span AND r.day = c.day AND r.stamp = c.stamp)"
    " AND NOT EXISTS (SELECT 1 FROM main.bar d WHERE"
    " d.venue = b.venue AND d.symbol = b.symbol AND d.span = b.span AND d.at = b.at AND"
    " (d.open, d.high, d.low, d.close, d.volume, d.source) IS"
    " (b.open, b.high, b.low, b.close, b.volume, b.source))"
)
DUE = (  #: the changed days a roll from a moment reads, each with the stamp it read
    "SELECT c.venue, c.symbol, c.span, c.day, c.stamp FROM hot.changed c"
    " WHERE c.day >= ? / 86400 AND"  # the day the moment falls in too: marked rolled only whole
    " NOT EXISTS (SELECT 1 FROM main.rolled r WHERE r.venue = c.venue AND r.symbol = c.symbol"
    " AND r.span = c.span AND r.day = c.day AND r.stamp = c.stamp)"
)
ROLLED = "REPLACE INTO rolled VALUES (?, ?, ?, ?, ?)"  #: each day at the stamp it was read
LOCK = "DELETE FROM main.rolled WHERE 0"  #: writes nothing, takes the long database's lock
NEW_HELD = (
    "SELECT h.* FROM hot.held h WHERE NOT EXISTS (SELECT 1 FROM main.held d WHERE"
    " d.venue = h.venue AND d.symbol = h.symbol AND d.span = h.span)"
)


def _found(dst: sqlite3.Connection, start: int) -> tuple[list[Any], list[Any], list[Any]]:
    """The changed days a roll from start marks rolled, their bars the long database lacks, and
    the lines and spans it never held."""
    return (
        dst.execute(DUE, (start,)).fetchall(),
        dst.execute(NEW, (start,)).fetchall(),
        dst.execute(NEW_HELD).fetchall(),
    )


DAY_KEY = (  #: a changed day's stamp in the short database, and the stamp the long one rolled
    "SELECT (SELECT stamp FROM hot.changed WHERE venue = ?1 AND symbol = ?2 AND span = ?3"
    " AND day = ?4), (SELECT stamp FROM main.rolled WHERE venue = ?1 AND symbol = ?2"
    " AND span = ?3 AND day = ?4)"
)


def _unmoved(dst: sqlite3.Connection, due: list[Any]) -> set[tuple[Any, ...]]:
    """Of the days read before the lock, those still at the stamp read and not rolled since, each
    looked up by its key: a day changed or rolled meanwhile is left to the next roll."""
    kept = set()
    for venue, symbol, span, day, stamp in due:
        now, rolled = dst.execute(DAY_KEY, (venue, symbol, span, day)).fetchone()
        if now == stamp and rolled != stamp:
            kept.add((venue, symbol, span, day))
    return kept


def roll(hot: Path, since: datetime = EPOCH) -> str:
    """The short database's bars of every span it holds, from since (every day by default: the
    nightly `--roll`; a keeper round gives the week kept hot), copied, source kept and nothing
    changed, into the long one, which keeps every timeframe; in words. Only a day the writer
    changed since its last roll is read (bars.Round._landed marks it), and of it only a bar the
    long one lacks or holds differently is written. It reads without the long one's lock, so a
    roll with nothing new never waits and a writer's round begins beside the read (12 Dec: two
    reads of 4.9 s under the lock passed the 5 s a writer waits); under it only the found days'
    stamps are looked up by key, and a day changed or rolled since is left to the next roll, so
    two rolls never cross; a day begun before since is read, never marked rolled. No list of
    spans is kept here (failure pattern 18)."""
    if not hot.is_file():
        raise FileNotFoundError(f"{hot}: no live day to roll")
    long = bars.files(hot)[bars.DAILY]
    for file in (hot, long):  # each gains any newer table; the short one, its days marked
        with closing(bars.opened(file)):
            pass
    rows: list[Any] = []
    with closing(sqlite3.connect(long, timeout=bars.WAIT)) as dst:
        if dst.execute(bars.MADE).fetchone() is None:  # a first roll makes the long database
            with dst:
                for table in bars.SCHEMA:
                    dst.execute(table)
        dst.execute("ATTACH DATABASE ? AS hot", (str(hot),))
        start = int((since - EPOCH).total_seconds())
        found, rows = _found(dst, start), []  # read with no lock: a writer's round begins beside it
        if any(found):
            dst.execute("BEGIN")
            # the long one's lock alone: IMMEDIATE takes the short one's
            with dst, bars.holding(long, "roll", lambda: dst.execute(LOCK)):
                due, rows, held = found
                unmoved = _unmoved(dst, due)  # under the lock, the found days' stamps by key
                due = [d for d in due if tuple(d[:4]) in unmoved]
                rows = [r for r in rows if (*r[:3], r[3] // 86400) in unmoved]
                dst.executemany(bars.HOLD, held)
                dst.executemany(bars.PUT, rows)
                dst.executemany(ROLLED, [d for d in due if d[3] * 86400 >= start])
    return f"roll: {len(rows)} bars of the live store copied to the long database"
