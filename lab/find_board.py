"""find_board - EACH FIND WAITING FOR THE LADDER, JUDGED ON DAYS ITS SEARCH NEVER READ (RB-828).

The search read every daily bar up to the seal (`history_bars.SEALED_TO`) and picked its finds
there (`grid_queue`), so those days prove nothing of a find. Here a find's own family, setting
and stop are run by the search's own engine (`cell.family`) over every bar held, the earlier
days only warming the rule, and only trades decided after the seal count: each filled at the
open after the bar that decided it and sold alike, its gain after both legs' costs as the search
charges them (`grid_search.LEG`). The first rung's own rule answers (`rung.decide`), and a find
that passes stands only while its chance times every try it was picked from is within the luck
rung's family limit (`luck.FAMILY`). The command reads the sealed door alone and never opens the
last year, so on today's prices every find waits, and says so: opening it is a seat's ruling.
A find pooled over a list, or of another bar size, is named as not judged. Nothing here is a
pass or a paper trial, and no mark, count or rung changes.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path

from desk import bars as store
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import cell, grid_queue, grid_search, history_bars, luck, rung, universe
from lab.grid_queue import Entry
from lab.presets import Overlay

STANDS = "stands"
NO_GAIN = "refused, no gain"
OVER_LUCK = "refused, luck"
TOO_FEW = "waits, too few trades"
UNSEEN = "waits, no day its search never read is held"
NOT_CALLED = "refused, the engine could not call it: "  #: and the engine's words


@dataclass(frozen=True)
class Judged:
    """One find's answer on the days after the seal: the first of them held, None if none."""

    first: date | None
    trades: int
    tries: int
    answer: str


def judged(entry: Entry, bars: Sequence[Bar]) -> Judged:
    """The find's own rule over all the bars, only trades decided after the seal counted."""
    after = [bar.day for bar in bars if bar.day > history_bars.SEALED_TO]
    if not after:
        return Judged(None, 0, entry.tries, UNSEEN)
    ints = tuple(int(value) for value in entry.setting)
    decided = cell.family(entry.family, bars, [ints])[0][Overlay(entry.stop)]
    if isinstance(decided, str):
        return Judged(after[0], 0, entry.tries, NOT_CALLED + decided)
    made = grid_search.trades_of(decided, [bar.open for bar in bars])
    gains = [
        sold / bought - 1 - 2 * Decimal(str(grid_search.LEG))
        for b, s, bought, sold in made
        if s is not None and sold is not None and bars[b - 1].day > history_bars.SEALED_TO
    ]
    with localcontext(ARITHMETIC):
        t = rung.standard_errors(gains)
    answer = rung.decide(len(gains), t)
    if answer is rung.Answer.THIN or t is None:
        return Judged(after[0], len(gains), entry.tries, TOO_FEW)
    if answer is rung.Answer.FAIL:
        return Judged(after[0], len(gains), entry.tries, NO_GAIN)
    chance = luck.tail(float(t), len(gains) - 1)
    lucky = chance * entry.tries > luck.FAMILY
    return Judged(after[0], len(gains), entry.tries, OVER_LUCK if lucky else STANDS)


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.find_board`: one line a find on the waiting list, read by the sealed door."""
    if argv:
        raise SystemExit(f"{argv}: the board takes no words; it reads the whole waiting list")
    home = Path(env["KESTREL2_DATA"])
    door = history_bars.Daily(history_bars.database(home), sealed=True)
    lines = {f"{each.venue}-{each.symbol}": each for each in universe.UNIVERSE}
    for entry in grid_queue.waiting(home / grid_queue.WAITING_FILE):
        named = f"{entry.family} {entry.setting} {entry.line} {entry.timeframe} {entry.stop}"
        if entry.line not in lines:
            sys.stdout.write(f"{named}: not judged, pooled over a list\n")
        elif entry.timeframe != store.DAILY:
            sys.stdout.write(f"{named}: not judged, not a daily find\n")
        else:
            try:
                got = judged(entry, door(lines[entry.line]))
            except grid_queue.ODD as why:  # told by name here: one find never stops the rest
                sys.stdout.write(f"{named}: not judged, {why}\n")
                continue
            sys.stdout.write(f"{named}: {got.tries} tries, {got.trades} trades, {got.answer}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
