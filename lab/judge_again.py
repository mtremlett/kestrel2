"""judge_again - A RULE DECIDED AGAIN: on its first sessions alone, so one that peeks at a later day
answers otherwise and is caught; and at every other setting it was searched over, so the walk can
choose its setting anew each year (RB-1059). It holds the one answer to what a name decides
(`decide`), read by the board, the ranking, the ticket and the traded lines alike."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    card_board,
    card_rows,
    judge_book,
    judge_catalogue,
    judge_strategies,
    rulebook,
    search_door,
    variants,
)
from lab.judge_strategies import Again

if TYPE_CHECKING:
    from lab import judge_job

Grid = NDArray[np.int64]
Door = Callable[[Line], Sequence[Bar]]
FEWEST_SETTINGS = 3  #: under this many there is no stretch to choose the middle of


def _decisions(
    name: str, funds: Sequence[Sequence[Bar]], closes: Grid, days: Sequence[date]
) -> Grid:
    """What a name decides after each close, a day by fund."""
    if name in judge_strategies.THE_FOUR:
        return judge_strategies.THE_FOUR[name](closes)
    if name in search_door.names():  #: the frozen list's, made with the sessions' days
        return search_door.decided(name, closes, tuple(days))
    return judge_catalogue.decided(name, funds)


def decide(
    name: str, funds: Sequence[Sequence[Bar]], closes: Grid, days: Sequence[date]
) -> tuple[Grid, judge_book.How | None, str]:
    """THE ONE ANSWER to what a name decides and how its book trades it, with the row's words: read
    by the board, the ranking, the ticket and the traded lines, so none can book it otherwise."""
    made = _decisions(name, funds, closes, days)
    if name in judge_strategies.THE_FOUR or name in search_door.names():
        return made, None, ""
    return made, *judge_catalogue.trades(name, funds, closes, days)


def searched(name: str) -> Mapping[str, tuple[str, ...]]:
    """Every setting a rule was searched over, by its own name, each with those one step away from
    it in one setting alone: a ranged row's variants, or the settings filed beside a rule as rules
    of their own. None for a rule of one setting."""
    base = name.partition("[")[0]
    spec = rulebook.specs().get(base)
    if spec is None or not spec.ranges:
        filed = [n for n in judge_catalogue.fed() if n == base or n.startswith(f"{base}[")]
        if len(filed) < FEWEST_SETTINGS or base not in filed:
            return {}
        return {n: tuple(filed[1:]) if n == base else (base,) for n in filed}
    steps = [list(values) for values in spec.ranges.values()]
    made = {
        tuple(
            row.index(value) for row, value in zip(steps, one.setting, strict=True)
        ): one.spec.name
        for one in variants.variants(spec)
    }
    return {
        named: tuple(
            other
            for spot, other in made.items()
            if sum(abs(a - b) for a, b in zip(at, spot, strict=True)) == 1
        )
        for at, named in made.items()
    }


def rule(name: str, funds: Sequence[Sequence[Bar]], closes: Grid, days: Sequence[date]) -> Again:
    """A board's rule as it is decided again: on its first sessions, each fund's bars cut there; at
    another setting, on them all."""

    def cut(sessions: int) -> Grid:
        known = [bars[:sessions] for bars in funds]
        return _decisions(name, known, closes[:sessions], days[:sessions])

    return Again(cut, searched(name), lambda setting: judge_catalogue.weights(setting, funds))


class Cut:
    """A price door that knows nothing after its last day, but of the fund told `whole`."""

    def __init__(self, door: judge_job.Once, last: date, whole: str) -> None:
        self._door, self._last, self._whole = door, last, whole

    def __call__(self, line: Line) -> Sequence[Bar]:
        return self._known(line, self._door(line))

    def traded(self, line: Line) -> Sequence[Bar]:
        """The line's bars as traded, to the same day."""
        return self._known(line, self._door.traded(line))

    def _known(self, line: Line, bars: Sequence[Bar]) -> Sequence[Bar]:
        if line.symbol.removesuffix(TAG) == self._whole:
            return bars
        return [bar for bar in bars if bar.day <= self._last]


def card(name: str, door: Door, days: Sequence[date]) -> Again:
    """A faithful card's row as it is decided again: read whole from a door cut after a session. Its
    cash fund, where the row never reads it, is left whole: it decides nothing, and a grid that
    begins before the fund did (SHY, 2002) asks its first price for the cash of those years."""
    from lab import judge_job  #: it reads the board, which reads this file

    once = judge_job.Once(door)
    row = card_rows.one(name, card_rows.CARDS)
    cash = "" if card_board.CASH in (*row.lines, *row.reads) else card_board.CASH

    def cut(sessions: int) -> Grid:
        return card_board.read(name, Cut(once, days[sessions - 1], cash)).decided

    return Again(cut)
