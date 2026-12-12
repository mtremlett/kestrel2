"""live - THE LIVE SESSION'S ONLY SOURCE OF BARS: a line's newest ended five-minute bars asked
of IB Gateway's paper port through the desk's one door (desk/paper.py), read-only, as its own
client (CLIENT, never 222, 223 or 225), one line at a time PACING seconds apart. His ruling of
16 November 2026: live prices are IBKR's only; the archive (Yahoo, a quarter of an hour late)
only backfills a past day. A line the broker gives nothing for is refused with words that say
so, never filled from anywhere else."""

from __future__ import annotations

import queue
import re
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import bars, listing, paper, venues
from desk.bars import Five
from desk.lines import POLLED_LINES, TRADED, Line
from desk.spans import Timed

#: THE TABLE OF GATEWAY CLIENT IDS beside paper.DESK 222, conformance 223, ZOO 224 and history 225:
#: two jobs on one id are refused ('326'), so each job here takes its own
CLIENT = 226  #: the keeper's five-minute round's own client id at the gateway
MINUTE_CLIENT = 230  #: the keeper's `--live` minute round's own client id
#: the `--live` round's two lines ask side by side, one client id each: its own and one more
MINUTE_CLIENTS = (MINUTE_CLIENT, 240)
GREEN_CLIENT = 231  #: the runner's greenkeeper's own client id (its `CLIENT` reads this)
STREAM_CLIENT = 233  #: the resident keeper's (`--stream`) trade streams' own client id
#: a polled round's own client ids by its minutes (two conversations as one id are refused): its
#: lines ask side by side, one id each, so a slow history farm costs the round a few waits
POLLED_CLIENTS = {
    5: (227, 250, 251, 252),
    15: (228, 253, 254, 255),
    60: (229, 256, 257, 258),
}
#: the five-minute round's lines ask side by side, one client id each: its own CLIENT and six more
ROUND_CLIENTS = (CLIENT, 234, 235, 236, 237, 238, 239)
SIDE_BY_SIDE = len(
    ROUND_CLIENTS
)  #: lines asked at once: a slow history farm costs the round one wait
QUIET = 20.0  #: seconds a resident stream waits for the gateway before it looks at the clock
PACING = (
    3.0  #: seconds between asks: 20 lines a round, 40 asks in ten minutes, inside the limit of 60
)
HEAL = 24  #: bars asked, two hours: a round missed heals at the next
#: the gateway's word that a history farm is down: its code (2103, 2105) and the farm named
FARM_DOWN = re.compile(r"says (?P<code>210[35]):.*?(?P<farm>\b[a-z]+hmds\b)")
BAR = timedelta(minutes=5)
MINUTE = timedelta(minutes=1)
Newest = Callable[[Line, str, str, int, paper.Door], tuple[Five, ...]]
Wait = Callable[[float], object]  #: what lets time pass between asks
NewestMinutes = Callable[[Line, str, str, int, paper.Door], tuple[Timed, ...]]
MINUTES = "1m"  #: the span of the one-minute bars
FIRST = 3600  #: seconds of one-minute bars asked of a line with none held
#: seconds one minute question may wait in all: under the keeper job's 55, so a slow answer is a
#: named stale line, never the whole job killed (the lines ask side by side, so one wait bounds all)
MINUTE_SECONDS = 40.0
#: seconds the lookup of how the broker lists the lines may wait, before the bars question: with
#: MINUTE_SECONDS under 50, leaving 5 for start-up and the write (a slow lookup is a named refusal)
LISTING_SECONDS = 10.0
MOST = 86400  #: the most one question of one-minute bars may reach back
#: seconds one five-minute question may wait: a line that runs out its time is named at once,
#: in batches of SIDE_BY_SIDE, and the round must end inside the keeper job's 240 seconds,
#: so a slow answer is a named stale line, never the whole round killed
ROUND_SECONDS = 45.0


class Untradeable(ValueError):
    """The broker has no definition for the line: it cannot be traded, which is no miss."""


def newest_fives(
    line: Line, contract: str, route: str, count: int, mine: paper.Door
) -> tuple[Five, ...]:
    """The line's newest `count` five-minute bars, ending within ROUND_SECONDS in all."""
    return paper.bars(
        line, contract, route, "5 mins", count * 300, paper._five, mine, within=ROUND_SECONDS
    )


def ibkr(
    home: Path,
    wait: Wait = time.sleep,
    newest: Newest = newest_fives,
    listed: Callable[..., dict[str, listing.Listing | listing.Unlisted]] = listing.kept,
    history: Newest | None = None,
) -> Callable[[Line, datetime], tuple[Five, ...]]:
    """The question of a line's ended bars at a moment, in the line's own currency. The broker's
    listings are read once, from the desk's kept ones in home. A line the answer leaves silent is
    asked once for IBKR's history bar (`history`, else the same question), returned as `History`;
    one whose farm the gateway reports down is a `Gap`; else the refusal names the history wait."""
    free: queue.LifoQueue[paper.Door] = queue.LifoQueue()  # a lone asker keeps CLIENT
    for client in reversed(ROUND_CLIENTS):
        free.put(paper.Door(client))
    door = _door(home, wait, listed, paper.Door(CLIENT))

    def ask(line: Line, now: datetime) -> tuple[Five, ...]:
        one = door(line, now)
        mine = (
            free.get()
        )  # at most SIDE_BY_SIDE asks run at once (`keeper_live.together`), so one is always free
        try:
            got = _answered(line, one, mine, newest, history or newest)
        finally:
            free.put(mine)
        scale = one.magnifier
        out = tuple(
            replace(
                b,
                open=b.open / scale,
                high=b.high / scale,
                low=b.low / scale,
                close=b.close / scale,
            )
            for b in got
            if b.start + BAR <= now
            and (session := venues.open_at(line.venue, b.start))
            and b.start < session.close
        )
        return History(out) if isinstance(got, History) else out

    return ask


class History(tuple[Five, ...]):
    """Bars that are IBKR's history bar of the five minutes, asked after the line's first answer
    was silent: marked, so the round says so."""


class Gap(ValueError):
    """The gateway reports the line's history farm down: a named gap, with the farm and its code,
    for the backfill's ranked sources to fill; no bar is written."""


def _answered(
    line: Line, one: listing.Listing, mine: paper.Door, newest: Newest, history: Newest
) -> tuple[Five, ...]:
    """A line's bars as the broker gives them; if silent, its history bar asked once, and marked."""
    words = _unanswered(line, "5 mins")
    try:
        if got := newest(line, one.contract, one.exchange, HEAL, mine):
            return got
        fault: Exception = ValueError("no bars")
    except TimeoutError as err:  # the whole wait is spent: asking again would double it
        raise ValueError(f"{words}: timed out after {ROUND_SECONDS:g} seconds ({err})") from err
    except (OSError, ValueError) as err:
        fault = err
    if down := FARM_DOWN.search(str(fault)):
        raise Gap(f"{words}: gap, {down['farm']} reports {down['code']} (down)") from fault
    try:
        if got := history(line, one.contract, one.exchange, HEAL, mine):
            return History(got)
    except (OSError, ValueError) as err:
        raise ValueError(f"{words}: {fault}; asked again: {err}") from err
    raise ValueError(f"{words}: {fault}")


def _unanswered(line: Line, size: str) -> str:
    """The words of a line the gateway left unanswered: the line, IBKR's history question at its
    bar size, never a missing real-time subscription (`paper.newest` asks the history request)."""
    return f"IBKR history question ({size} bars) for {line.symbol} unanswered"


def _door(
    home: Path,
    wait: Wait,
    listed: Callable[..., dict[str, listing.Listing | listing.Unlisted]],
    mine: paper.Door,
    lines: tuple[Line, ...] | None = None,
) -> Callable[..., listing.Listing]:  # (line, now, via: the door to ask on, default its own)
    """The one way to the gateway for a line: the live reader's door, the listing of each of
    `lines` (read once from home's kept ones) and PACING seconds between one ask and the next."""
    known: dict[str, listing.Listing | listing.Unlisted] = {}
    asked: list[str] = []

    turn = threading.Lock()  # the round's lines ask side by side: one reads the listings, once

    def door(line: Line, now: datetime, via: paper.Door | None = None) -> listing.Listing:
        with turn:
            if not known:
                known.update(
                    listed(
                        home,
                        now,
                        TRADED if lines is None else lines,
                        via or mine,
                        within=LISTING_SECONDS,
                    )
                )
            if (one := known.get(line.symbol)) is None:
                raise ValueError(
                    f"{line.symbol} is not a line of the desk: the broker was not asked"
                )
            if isinstance(one, listing.Unlisted):
                raise Untradeable(f"{line.symbol} has no IBKR definition to ask: {one.reason}")
            paced = bool(asked)
            asked.append(line.symbol)
        if paced:
            wait(PACING)
        return one

    return door


def _minute(fields: list[str]) -> Timed:
    """One one-minute bar of an answer, its price and volume checked by the one parser of a bar's
    fields (`paper._five`, given a start that is a five-minute mark so only the rest is judged);
    the start is then read as any minute."""
    checked = paper._five(["0", *fields[1:]])
    at = datetime.fromtimestamp(int(paper.number(fields[0], fields)), UTC)
    return Timed(
        MINUTES, at, checked.open, checked.high, checked.low, checked.close, checked.volume
    )


def newest_minutes(
    line: Line, contract: str, route: str, seconds: int, mine: paper.Door
) -> tuple[Timed, ...]:
    """The line's one-minute bars of the last `seconds` (the last may still be forming) from the
    paper gateway, oldest first, trades only: `paper.bars` at a minute's size."""
    return paper.bars(line, contract, route, "1 min", seconds, _minute, mine, within=MINUTE_SECONDS)


def minutes(
    home: Path,
    hot: Path,
    wait: Wait = time.sleep,
    newest: NewestMinutes = newest_minutes,
    listed: Callable[..., dict[str, listing.Listing | listing.Unlisted]] = listing.kept,
    clients: tuple[int, ...] = MINUTE_CLIENTS,
) -> Callable[[Line, datetime], tuple[Timed, ...]]:
    """The question of a line's ended one-minute bars since the last held in hot (an hour's if
    none), in the line's own currency. Refusals are worded as the five-minute question's. Up to
    len(clients) questions may run at once, each on its own client id."""
    doors = [paper.Door(client) for client in clients]
    free: queue.LifoQueue[paper.Door] = queue.LifoQueue()
    for spare in reversed(doors):
        free.put(spare)
    door = _door(home, wait, listed, doors[0], POLLED_LINES)

    def ask(line: Line, now: datetime) -> tuple[Timed, ...]:
        mine = free.get()  # the caller asks at most len(clients) at once, so one is free
        try:  # the id is put back whatever fails, and the listing is read on it too
            one = door(line, now, mine)
            back = now - timedelta(seconds=MOST)
            held = bars.timed(hot, line, MINUTES, back, now) if hot.is_file() else ()
            since = int((now - held[-1].start).total_seconds()) + 60 if held else FIRST
            try:
                got = newest(line, one.contract, one.exchange, min(max(since, 120), MOST), mine)
            except (OSError, ValueError) as fault:
                raise ValueError(f"{_unanswered(line, '1 min')}: {fault}") from fault
        finally:
            free.put(mine)
        scale = one.magnifier
        return tuple(
            replace(
                b,
                open=b.open / scale,
                high=b.high / scale,
                low=b.low / scale,
                close=b.close / scale,
            )
            for b in got
            if b.start + MINUTE <= now
            and (session := venues.open_at(line.venue, b.start))
            and b.start < session.close
        )

    return ask
