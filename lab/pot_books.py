"""pot_books - THE FILE OF BOOKS THE WHOLE-POT TEST JUDGES (RB-1156), a command run by hand:
`python -m lab.pot_books <data folder> 1` at true costs, or `2` at twice. The books are the frozen
list's, today the plain four-line holding alone, its gain of each day as its replay kept it. Beside
them stand the market, the desk's yardstick, and cash, the board's sterling cash fund, both with
their dividends in, by the same sealed door: each
move runs from the day kept before, the first from the first day held, each gain's day named,
so a session the holding missed is in the next move, and no cost is taken from it, the harder test.
The early days, which weigh the books, are the first half, fixed here before any answer is seen.
A file is kept once: one that differs is told, never written over. A list, a day or a price it
lacks is refused by name.
It freezes no list and judges nothing."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

from desk.lines import BOARD, TAG, YARDSTICK, Line
from desk.orders import BALANCED_WORD
from lab import history_bars
from lab.balanced_replay import DAYS_FILE, REPLAY_FILE, TWICE_FILE, Door, _keep_days
from lab.judge_pot import FROZEN_LIST
from lab.universe_parts import BROAD

POT_FILES = {  #: what the pot's judge reads, under the data folder, by times the true costs
    1: Path("judge") / "pot_books.json",
    2: Path("judge") / "pot_books_twice.json",
}


#: the London fund of the board's cash kind: what cash paid
STERLING_CASH = next(line for line in BOARD if line.symbol == BROAD["cash"][1])


def _listed(home: Path) -> None:
    """Refuses a pot with no list frozen, or one naming a strategy whose days nobody keeps."""
    file = home / FROZEN_LIST
    if not file.exists():
        raise ValueError(f"no list is frozen in {file}: freeze it before its books are made")
    names = json.loads(file.read_text(encoding="utf-8"))["books"]  # bounded: one frozen list
    if bookless := [name for name in names if name != BALANCED_WORD]:
        raise ValueError(f"on the frozen list with no book of days: {', '.join(bookless)}")


def _held(home: Path, times: int) -> tuple[str, dict[str, float]]:
    """The first day the holding was held, and its kept gain of each day after, in order."""
    answer, days = home / REPLAY_FILE, home / (DAYS_FILE if times == 1 else TWICE_FILE)
    for file in (answer, days):
        if not file.exists():
            raise ValueError(f"{BALANCED_WORD}: its days are not kept, no {file}: replay it first")
    first = json.loads(answer.read_text(encoding="utf-8"))["first"]  # bounded: one answer
    kept = json.loads(days.read_text(encoding="utf-8"))  # bounded: one run's days
    return first, dict(sorted((kept if times == 1 else kept["gains"]).items()))


def _moves(door: Door, fund: Line, days: Sequence[str]) -> list[float]:
    """The fund's move, dividends in, from each of `days` to the next; a day it lacks is
    refused by date, and so is a store with no dividends-in history of it."""
    line = replace(fund, symbol=fund.symbol + TAG, adjusted=True)
    close = {bar.day.isoformat(): bar.close for bar in door(line)}
    if lacking := [day for day in days if day not in close]:
        raise ValueError(f"{line.symbol} has no price on {', '.join(lacking)}")
    return [float(close[day] / close[before] - 1) for before, day in pairwise(days)]


def main(argv: Sequence[str], door: Door | None = None) -> int:
    """Makes the file at the costs asked and keeps it once; 1 when the kept one differs."""
    home, asked = Path(argv[0]), list(argv[1:])
    if asked not in (["1"], ["2"]):
        raise ValueError(f"say the costs, true (1) or twice (2), not {' '.join(asked) or 'none'}")
    times = int(asked[0])
    _listed(home)
    first, gains = _held(home, times)
    door = door or history_bars.Daily(history_bars.database(home), sealed=True).traded
    market = _moves(door, YARDSTICK, [first, *gains])
    cash = _moves(door, STERLING_CASH, [first, *gains])
    books = {BALANCED_WORD: list(gains.values())}
    said = {"insample": len(market) // 2, "market": market, "cash": cash, "books": books}
    said["days"] = list(gains)
    return _keep_days(home / POT_FILES[times], said | {"times_true_costs": times})


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] or [os.environ["KESTREL2_DATA"]]))
