"""judge_trawl - each single-line winner of the trawl's board put to the new ladder
(`judge_final.answer`), its luck bar raised by that winner's own count of tries. The old ladder
is not asked. The winner's book is handed in, or `stored` reads it from the line's stored
daily prices."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import numpy as np

from desk import lines
from desk.store import Bar
from lab import cell, judge, judge_board_crash, judge_book, judge_crash, judge_final, judge_tries
from lab.judge_planted import PlantedMarket

SURVIVAL_DRAW = (
    0  #: the one seed of the survival rung's redrawn histories, so a rerun answers alike
)

WINNERS_FILE = "trawl-winners.json"  #: the board the old wide search wrote, in the data folder
TICKER = "ticker-specific"  #: a winner of one line's own settings, never pooled


@dataclass(frozen=True)
class Winner:
    """A line's winner for a row: its setting and the figures that earned it."""

    line: str
    row: str
    rule: str  #: the setting's own strategy name
    setting: tuple[str, ...]
    depth: int  #: steps inside its plateau
    trials: int  #: every trial of the row's family, the count it was corrected for
    chance: float  #: the deflated Sharpe's chance of beating luck's best
    yearly: float  #: the yearly Sharpe, never over the flag
    worst_in: str | None  #: the worst fold's in-sample t
    worst_out: str | None  #: the worst fold's out-of-sample t
    kind: str = TICKER
    lines: int = 1  #: the lines its verdict is pooled over: one for a ticker's own winner
    shuffled: str = ""  #: the share of searches on shuffled history as good (information only)


#: a winner -> its daily book and the named crashes it is read against
BookOf = Callable[[Winner], tuple[PlantedMarket, list[judge_crash.Crash]]]


class Judged(NamedTuple):
    """One winner's answer: its line and row, the luck mark it was asked at, and the answer."""

    line: str
    row: str
    mark: float
    final: judge_final.Final


def winners(home: Path) -> tuple[Winner, ...]:
    """The board's winners as they were written; its refused lines are not read."""
    path = home / WINNERS_FILE
    if not path.exists():
        raise FileNotFoundError(f"no {WINNERS_FILE} in {home}: there is no winner to judge")
    text = path.read_text(encoding="utf-8")  # bounded: one entry per line and row, rewritten whole
    rows = json.loads(text)["winners"]
    return tuple(Winner(**row | {"setting": tuple(row["setting"])}) for row in rows)


def judged(home: Path, book_of: BookOf) -> list[Judged]:
    """Every winner on the board in `home`, judged at the mark its own tries set."""
    out = []
    for won in winners(home):
        strategy, crashes = book_of(won)
        final = judge_final.answer(strategy, crashes, SURVIVAL_DRAW, won.trials)
        out.append(Judged(won.line, won.row, judge_tries.mark(won.trials), final))
    return out


class Refused(ValueError):
    """A winner whose book cannot be made from its own line's daily prices, and why."""


def stored(door: Callable[[lines.Line], list[Bar]]) -> BookOf:
    """A book-maker reading each winner's line once through `door`: the whole stake held on the
    days the winner's own rule holds it, every cost paid by the one book, the named crashes on
    those sessions. A pooled winner or a rule its own line's daily prices cannot feed is refused."""

    def book_of(won: Winner) -> tuple[PlantedMarket, list[judge_crash.Crash]]:
        if won.kind != TICKER or won.lines != 1:
            raise Refused(
                f"{won.line} {won.row}: pooled over {won.lines} lines, not one line's own"
            )
        symbol, _, venue = won.line.rpartition(".")
        line = lines.held(venue, symbol)
        bars = door(line)
        if not bars:
            raise Refused(f"{won.line} {won.row}: the store holds no daily prices")
        try:
            own = cell.Cell(won.rule, line, bars[0].day, bars[-1].day)
            held = cell._held(own, bars)
        except (ValueError, TypeError, KeyError) as err:
            raise Refused(
                f"{won.line} {won.row}: its rule cannot be fed from daily prices: {err}"
            ) from err
        days = tuple(b.day for b in bars)
        closes = np.array([[int(b.close * 100)] for b in bars], dtype=np.int64)
        weights = np.where(held, judge_book.TAKEN, 0).astype(np.int64)[:, None]
        book = judge_book.run(closes, weights, judge.CAPITAL, judge_book.Costs())
        return PlantedMarket(closes, weights, book), judge_board_crash.named(days)

    return book_of
