"""keeper_live - THE LIVE DAY'S PART OF THE KEEPER: a venue's five-minute round taken from IBKR's
paper gateway into the short database, and the archive's bars of the days before it, backfilled.
desk.keeper calls it in each venue's hours; the words it returns are the keeper's."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from desk import archive, bars, live, venues
from desk.bars import Five
from desk.lines import YARDSTICK, Line
from desk.spans import EPOCH, Timed
from desk.store import Refused

RECENT = timedelta(days=7)  #: how far back a five-minute round asks: the week kept hot
Ask = Callable[[Line, datetime], tuple[Five, ...]]
MINUTES = live.MINUTES  #: the span of the live keeper's bars: the one-minute bars
PER_RUN = (
    2  #: lines asked each minute: twenty lines, each once in ten minutes, inside IBKR's pacing
)
LATE = timedelta(minutes=2)  #: how stale a due line's newest bar may be
Minutes = Callable[[Line, datetime], tuple[Timed, ...]]
NONE = live.Untradeable.__name__ + ":"  #: how a refusal begins for a line the broker cannot define


def recent(line: Line, now: datetime) -> tuple[Five, ...]:
    """The archive's five-minute bars of the last week, asked of it for the backfill."""
    return archive.fetch_five(line, now, RECENT)


def round_(
    hot: Path,
    mine: Sequence[Line],
    now: datetime,
    ask: Ask,
    back: Ask,
) -> tuple[str, bool]:
    """A venue's five-minute round into the fast store, in words, and whether it was a miss."""
    answers = archive.gather(sorted(mine, key=lambda line: line != YARDSTICK), now, ask)
    refused = sum(isinstance(answer, Refused) for answer in answers.values())
    faulted = sum(bool(f) for f in bars.keep(hot, answers, bars.Source.IBKR).values()) - refused
    old = archive.gather(mine, now, back)
    gaps = sum(isinstance(answer, Refused) for answer in old.values())
    past = {
        line: answer
        if isinstance(answer, Refused)
        else [b for b in answer if b.start.date() < now.date()]
        for line, answer in old.items()
    }
    bars.keep(hot, past, bars.Source.BACKFILL)
    ends = [b.start + live.BAR for a in answers.values() if not isinstance(a, Refused) for b in a]
    late = "no bar landed"
    if ends:
        late = f"newest bar landed {(now - max(ends)).seconds // 60} minutes after it ended"
    words = (
        f"{mine[0].venue}: five-minute round: {len(mine) - refused} of {len(mine)} lines "
        f"kept, {faulted} of them with faults listed, {refused} refused by the broker "
        f"({next((a.reason for a in answers.values() if isinstance(a, Refused)), 'none')}); "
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
) -> list[tuple[str, bool]]:
    """EVERY VENUE'S FIVE-MINUTE ROUND, before any daily ask: the venues in session (or settled
    within `settled` of closing) each taken whole, under the caller's own deadline."""
    told = []
    for venue in sorted({line.venue for line in lines}):
        if venues.open_at(venue, now) or venues.open_at(venue, now - settled):
            told.append(round_(hot, [ln for ln in lines if ln.venue == venue], now, ask, back))
    return told


def due(lines: Sequence[Line], now: datetime) -> tuple[Line, ...]:
    """The lines asked this minute: the next PER_RUN of the rota, which turns once a minute."""
    slot = int(now.timestamp()) // 60
    return tuple(lines[(slot * PER_RUN + k) % len(lines)] for k in range(PER_RUN))


def _asked(
    hot: Path, mine: Sequence[Line], now: datetime, ask: Minutes
) -> tuple[list[str], list[str]]:
    """The lines asked for their one-minute bars and kept as IBKR's; each one refused, or whose
    newest bar is later than LATE, in words; and apart, each the broker has no definition for."""
    with bars.writing(
        hot, bars.Source.IBKR, (bars.FIVE,)
    ) as started:  # a line with no history is started
        for line in mine:
            started.timed(line, MINUTES, ())
    answers = archive.gather(mine, now, ask)
    with bars.writing(hot, bars.Source.IBKR, (bars.FIVE,)) as kept:
        for line, answer in answers.items():
            if not isinstance(answer, Refused):
                kept.timed(line, MINUTES, answer)
    stale, none = [], []
    for line, answer in answers.items():
        if isinstance(answer, Refused) and answer.reason.startswith(NONE):
            none.append(line.symbol)
        elif isinstance(answer, Refused):
            stale.append(f"{line.symbol}: {answer.reason}")
        elif not answer or now - max(b.start for b in answer) - live.MINUTE > LATE:
            stale.append(f"{line.symbol}: no bar within {LATE.seconds // 60} minutes")
    return stale, none


def minute_round(
    hot: Path, lines: Sequence[Line], now: datetime, ask: Minutes
) -> tuple[str, list[str]]:
    """One run of `--live`: the due lines in session asked for their one-minute bars, kept as
    IBKR's; the words, and each line whose newest bar is later than LATE or was refused."""
    mine = [line for line in due(lines, now) if venues.open_at(line.venue, now)]
    stale, none = _asked(hot, mine, now, ask)
    paced = sum("pacing" in words.lower() for words in stale)
    untradeable = f", untradeable: {' '.join(none)}" if none else ""
    return (
        f"live: one-minute bars asked for {len(mine)} lines, {len(stale)} stale, "
        f"pacing {paced}{untradeable}",
        stale,
    )


def polled_round(
    hot: Path, lines: Sequence[Line], now: datetime, ask: Minutes, minutes: int, rate: int
) -> tuple[str, int, int]:
    """One polled round of the `minutes` interval: the next `rate` lines of its rota, those in
    session, asked once each for their one-minute bars; the words, the requests made and the
    pacing refusals among them, which the keeper feeds to keeper.pace for the next rate."""
    slot = int(now.timestamp()) // (60 * minutes)
    rota = [lines[(slot * rate + k) % len(lines)] for k in range(min(rate, len(lines)))]
    mine = [line for line in rota if venues.open_at(line.venue, now)]
    stale, _ = _asked(hot, mine, now, ask)
    refusals = sum("pacing" in words.lower() for words in stale)
    words = (
        f"polled {minutes}-minute round: {len(mine)} requests, {len(stale)} stale, "
        f"{refusals} pacing refusals, rate {rate}"
    )
    return words, len(mine), refusals


ROLLED = (  #: every span the short database holds, its bars from a moment on, read by key
    "SELECT b.* FROM held h JOIN bar b ON b.venue = h.venue AND b.symbol = h.symbol"
    " AND b.span = h.span AND b.at >= ?"
)
HELD = "SELECT * FROM held"


def roll(hot: Path, since: datetime = EPOCH) -> str:
    """The short database's bars of every span it holds, from since (all, by default: the nightly
    `--roll`; a keeper round gives the week kept hot), copied, source kept and nothing changed,
    into the long one, which keeps every timeframe; in words. No list of spans is kept here
    (failure pattern 18: one kept by hand left 15m and 30m behind)."""
    if not hot.is_file():
        raise FileNotFoundError(f"{hot}: no live day to roll")
    with (
        closing(sqlite3.connect(hot)) as src,
        closing(sqlite3.connect(bars.files(hot)[bars.DAILY], timeout=bars.WAIT)) as dst,
    ):
        rows = src.execute(ROLLED, (int((since - EPOCH).total_seconds()),)).fetchall()
        held = src.execute(HELD).fetchall()
        with dst:
            for table in bars.SCHEMA:
                dst.execute(table)
            dst.executemany(bars.PUT, rows)
            dst.executemany(bars.HOLD, held)
    return f"roll: {len(rows)} bars of the live store copied to the long database"
