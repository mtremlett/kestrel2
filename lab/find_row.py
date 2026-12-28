"""find_row - A FIND OF THE SEARCH AS A ROW OF THE BOARD, UNDER ALL ITS TRIES (RB-828).

The board takes a find by its one name (`grid_queue.Entry.name`), which holds its family, setting,
line, stop and count of tries, so nothing can ask it as one try. Its grid is its own, as a card's
is: SPY, its line, cash. The search's own engine decides it on the bars the search read, traded at
the next open. Its tries, with every rule the desk ever tried, set luck's mark, the real-money mark
and the final judge's own. One the board has no row for is said by name with the reason."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from pathlib import Path

import numpy as np

from desk import bars as store
from desk.lines import Line
from desk.store import Bar
from lab import (
    card_board,
    cell,
    grid_queue,
    grid_search,
    judge_catalogue_tries,
    judge_final,
    judge_results,
    judge_rung_command,
    judge_strategies,
    judge_told,
)
from lab.card_board import CASH, MARKET, Door, Grid
from lab.grid_queue import Entry
from lab.judge_book import FULL, How
from lab.judge_filed import Refused
from lab.presets import Overlay

NO_TICKET = "a find of the search has no paper ticket yet: no London fund on file stands for it"
SEALED = "a find's last year stays sealed until a seat rules on it"


def is_find(name: str) -> bool:
    """Whether a name is a find's, whole or not: asked of every kept answer, where one the search
    could no longer make (its family's range has changed since) must stop no other's."""
    return name.startswith(grid_queue.FIND_HEAD)


def named(name: str | None) -> Entry | None:
    """The find a name says, or None for any other name; one that is not whole is refused."""
    if name is None or not is_find(name):
        return None
    try:
        _, family, values, venue, *symbol, timeframe, stop, tries = name.split("-")
        setting = tuple(int(value) for value in values.split("."))
        entry = Entry(family, setting, "-".join((venue, *symbol)), timeframe, stop, int(tries))
    except ValueError as fault:
        raise Refused(f"{name}: no find the search could have made") from fault
    walked = grid_search.WHOLE_RANGES.get(family, ())
    if entry.name != name or entry.tries < 1 or setting not in walked:
        raise Refused(f"{name}: no find the search could have made")
    return entry


def unasked(entry: Entry) -> str:
    """Why the board has no row for a find, before any price is read; "" when it has."""
    if entry.timeframe != store.DAILY:
        return f"its bars are {entry.timeframe}, and the ladder's rungs read daily closes"
    if (line := grid_queue.walked().get(entry.line)) is None:
        return "it is pooled over a list, or its line is none of the desk's"
    if line.venue != "US":
        return "its line is not New York's, whose sessions and market the rungs read"
    if line.symbol == CASH:
        return "its line is the ladder's cash"
    if line.leverage != 1 or line.factor != 1:
        return "its line is leveraged or short, and the market rung is not given its index"
    try:
        whole = named(entry.name) == entry
    except Refused:  # reason: the words below say it, and the board refuses the name if asked
        whole = False
    return "" if whole else "its setting or stop is none the search walks now"


def names(env: Mapping[str, str]) -> tuple[str, ...]:
    """The waiting finds the board can take and no proven ladder has answered, in their order: a
    find answered once is not asked again here until it is picked again from more tries, one in
    standing is by the hand-off alone."""
    if "KESTREL2_DATA" not in env:
        return ()
    home = Path(env["KESTREL2_DATA"])
    unproven = judge_final.Verdict.UNPROVEN.value
    done = {n for n, row in judge_results.newest(home).items() if row["verdict"] != unproven}
    waiting = grid_queue.waiting(home / grid_queue.WAITING_FILE)
    return tuple(e.name for e in waiting if not unasked(e) and e.name not in done)


def _decided(entry: Entry, bars: Sequence[Bar], days: Sequence[date], wide: int) -> Grid:
    """What the find holds after the close of each of `days`, by the search's engine: its line from
    the close that says buy to the one before the close that says sell. The bars must end on
    exactly those days, or a decision would be priced on another day's close."""
    if [bar.day for bar in bars[-len(days) :]] != list(days):
        raise card_board.Waits(f"{card_board.WAITS}{entry.line}: not one bar for each day")
    ints = tuple(int(value) for value in entry.setting)
    decided = cell.family(entry.family, bars, [ints])[0][Overlay(entry.stop)]
    if isinstance(decided, str):
        raise card_board.Waits(f"{card_board.WAITS}the engine could not call it: {decided}")
    held = np.zeros((len(bars), wide), dtype=np.int64)
    for bought, sold in decided:
        held[bought : len(bars) if sold is None else sold, -2] = FULL
    return held[-len(days) :]


def _true_moves(line: Line, closes: Grid, days: Sequence[date], door: Door) -> None:
    """Tell the command rung the moves on record of each fund of this grid, by the name it gives a
    grid not the board's own (`line-1`), as it checked them at the door. One that whole pence round
    by a penny at most is told as the grid holds it: rounding a share of pennies is over 2%."""
    ends = (card_board._listed(fund) for fund in (MARKET, CASH))
    funds = {fund.symbol: fund for fund in (next(ends), line, *ends)}  #: the market once
    judge_rung_command.check(door, list(funds.values()))
    for at, fund in enumerate(funds):
        moves = dict(judge_rung_command.TRUE[fund])
        for n, day in enumerate(map(str, days)):
            if n and day in moves:
                before, on = (int(pence) for pence in closes[n - 1 : n + 1, at])
                if before and on and abs(on - before * moves[day]) <= (1 + moves[day]) / 2:
                    moves[day] = on / before
        judge_rung_command.TRUE[f"line-{at}"] = moves


def row(entry: Entry, door: Door, take: Callable[..., tuple[str, ...]]) -> tuple[str, ...]:
    """The find's row, `take` the board's own hand that asks every rung of what is registered."""
    if why := unasked(entry):
        return (f"{entry.name}: skipped, {why}",)
    line = grid_queue.walked()[entry.line]
    try:
        if not (bars := list(door(line))):
            raise ValueError("no bar before the sealed year")
        ends = {fund: card_board._bars(door, fund, True) for fund in (MARKET, CASH)}
        first = max(bars[0].day, ends[MARKET][0].day)
        days = card_board._sessions({MARKET: ends[MARKET], line.symbol: bars}, first)
        cash = card_board._cash(ends[CASH], days, door)
        funds = [bars] if line.symbol == MARKET else [list(ends[MARKET]), bars]
        closes, opens = (
            np.column_stack([*(card_board._pence(f, days, of) for f in funds), cash[n]])
            for n, of in enumerate(("close", "open"))
        )
        decided = _decided(entry, bars, days, len(funds) + 1)
    except card_board.Waits as lacks:
        return (f"{entry.name}: {lacks}",)
    except ValueError as why:  #: the door's own word for a line it lacks, or the engine's
        return (f"{entry.name}: {card_board.WAITS}{line.symbol} is not held or not read: {why}",)

    def cut(sessions: int) -> Grid:
        known = [bar for bar in bars if bar.day <= days[sessions - 1]]
        return _decided(entry, known, days[:sessions], len(funds) + 1)

    warm = max(1, sum(int(value) for value in entry.setting) + 1 - (len(bars) - len(days)))
    judge_strategies.register(
        entry.name, closes, decided, how=How(fills=opens), warm=warm, days=days
    )
    judge_strategies.told_again(entry.name, judge_strategies.Again(cut))
    try:
        _true_moves(line, closes, days, door)
        return take(
            (entry.name,),
            closes,
            days,
            said=f"; a find of the search, one of {entry.tries} tries, on {line.symbol} from"
            f" {days[0]} to {days[-1]}, traded at the next open, prices as the search read them",
            volumes=judge_told.volumes([*funds, ends[CASH]], days),
            searched=entry.tries + judge_catalogue_tries.ledger(),
        )
    finally:  #: another grid's `line-1` is another fund
        for at in range(closes.shape[1]):
            judge_rung_command.TRUE.pop(f"line-{at}", None)
