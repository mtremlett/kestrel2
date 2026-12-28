"""find_row - A FIND OF THE SEARCH AS A ROW OF THE BOARD, UNDER ALL ITS TRIES (RB-828).

The board takes a find by its one name (`grid_queue.Entry.name`), which holds its family, setting,
line, stop and its count of tries, so nothing can ask it as one try. Its row is a grid of its own,
as a card's is: SPY first, the market every rung reads; its line; cash last. It is decided by the
search's own engine (`cell.family`) on the bars the search read, bought and sold at the open after
the close that decided it. Its tries, with every rule the desk ever tried, set luck's mark, the real
money mark and the final judge's own. A find the board has no row for (London's, the hour's, a
geared fund's) is said by name with the reason, never judged as something else.
`names` is what `judge_board --names` adds: the finds waiting that no proven ladder has answered."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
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
    judge_strategies,
    judge_told,
    judge_tries,
)
from lab.card_board import CASH, MARKET, Door, Grid
from lab.grid_queue import Entry
from lab.judge_book import FULL, How
from lab.judge_filed import Refused
from lab.presets import Overlay

NO_TICKET = "a find of the search has no paper ticket yet: no London fund on file stands for it"
SEALED = "a find's last year stays sealed until a seat rules on it"


def named(name: str | None) -> Entry | None:
    """The find a name says, or None for any other name; one that is not whole is refused."""
    if name is None or not name.startswith("find-"):
        return None
    _, family, values, venue, *symbol, timeframe, stop, tries = name.split("-")
    setting = tuple(int(value) for value in values.split("."))
    entry = Entry(family, setting, "-".join((venue, *symbol)), timeframe, stop, int(tries))
    if (
        entry.name != name
        or entry.tries < 1
        or setting not in grid_search.WHOLE_RANGES.get(family, ())
    ):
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
    return ""


def names(env: Mapping[str, str]) -> tuple[str, ...]:
    """The waiting finds the board can take and no proven ladder has answered, in their order: a
    find answered once is not asked again here, one in standing is by the hand-off alone."""
    if "KESTREL2_DATA" not in env:
        return ()
    home = Path(env["KESTREL2_DATA"])
    unproven = judge_final.Verdict.UNPROVEN.value
    done = {n for n, row in judge_results.newest(home).items() if row["verdict"] != unproven}
    waiting = grid_queue.waiting(home / grid_queue.WAITING_FILE)
    return tuple(e.name for e in waiting if not unasked(e) and e.name not in done)


def _held(entry: Entry, bars: Sequence[Bar]) -> Grid:
    """Whether the find is in its line after each close, by the engine that found it: from the close
    that says buy to the one before the close that says sell."""
    ints = tuple(int(value) for value in entry.setting)
    decided = cell.family(entry.family, bars, [ints])[0][Overlay(entry.stop)]
    if isinstance(decided, str):
        raise card_board.Waits(f"{card_board.WAITS}the engine could not call it: {decided}")
    held = np.zeros(len(bars), dtype=np.int64)
    for bought, sold in decided:
        held[bought : len(bars) if sold is None else sold] = FULL
    return held


def _again(
    entry: Entry, bars: Sequence[Bar], days: Sequence[date], wide: int
) -> Callable[[int], Grid]:
    """The find decided again on its bars up to one of the grid's first sessions, no later one."""

    def cut(sessions: int) -> Grid:
        grid = np.zeros((sessions, wide), dtype=np.int64)
        known = [bar for bar in bars if bar.day <= days[sessions - 1]]
        grid[:, -2] = _held(entry, known)[-sessions:]
        return grid

    return cut


def _read(line: Line, door: Door) -> list[Bar]:
    """The line's bars as the search read them; a line the store lacks waits by name."""
    try:
        bars = list(door(line))
    except ValueError as why:  #: the door's own word for a line it lacks
        raise card_board.Waits(f"{card_board.WAITS}{line.symbol} is not held: {why}") from why
    if not bars:
        raise card_board.Waits(f"{card_board.WAITS}{line.symbol} is not held")
    return bars


def row(
    entry: Entry,
    door: Door,
    judged: date,
    tries: Iterable[judge_tries.Try],
    keep: Path | None,
    take: Callable[..., tuple[str, ...]],
) -> tuple[str, ...]:
    """The find's row, `take` the board's own hand that asks every rung of what is registered."""
    if why := unasked(entry):
        return (f"{entry.name}: skipped, {why}",)
    line = grid_queue.walked()[entry.line]
    try:
        bars = _read(line, door)
        ends = {fund: card_board._bars(door, fund, True) for fund in (MARKET, CASH)}
        first = max(bars[0].day, ends[MARKET][0].day)
        days = card_board._sessions({MARKET: ends[MARKET], line.symbol: bars}, first)
        cash = card_board._cash(ends[CASH], days, door)
        funds = [bars] if line.symbol == MARKET else [list(ends[MARKET]), bars]
        closes, opens = (
            np.column_stack([*(card_board._pence(f, days, of) for f in funds), cash[n]])
            for n, of in enumerate(("close", "open"))
        )
        decided = np.zeros_like(closes)
        decided[:, -2] = _held(entry, bars)[-len(days) :]
    except card_board.Waits as lacks:
        return (f"{entry.name}: {lacks}",)
    warm = max(1, sum(int(value) for value in entry.setting) + 1 - (len(bars) - len(days)))
    judge_strategies.register(
        entry.name, closes, decided, how=How(fills=opens), warm=warm, days=days
    )
    again = judge_strategies.Again(_again(entry, bars, days, closes.shape[1]))
    judge_strategies.told_again(entry.name, again)
    return take(
        (entry.name,),
        closes,
        days,
        judged,
        tries,
        keep=keep,
        said=f"; a find of the search, one of {entry.tries} tries, on {line.symbol} from {days[0]}"
        f" to {days[-1]}, traded at the next open, prices as the search read them",
        volumes=judge_told.volumes([*funds, ends[CASH]], days),
        searched=entry.tries + judge_catalogue_tries.ledger(),
    )
