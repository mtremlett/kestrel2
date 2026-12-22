"""judge_walk - WALK-FORWARD: a strategy's setting is chosen on the days before each window alone,
and the unseen windows become one daily book.

A strategy is a function of the closes and one setting that says what it holds each day (as
`judge_strategies.held`). For each window the setting is chosen on the days before the window's
first day and nothing after it: each setting's book is made on those days and the one taken is the
middle of the best stretch (a setting is scored by the worst of its own mean daily return and its
two neighbours', so a lone peak, and a setting at either end of the list, never wins). The window's
book is then made from the money the window before it ended with, and the windows joined are one
daily book. Where there is one setting nothing is chosen, and the step says so. The mark, the
answers and the pass or refusal are another card's."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from lab import judge_book

Grid = NDArray[np.int64]
Strategy = Callable[[Grid, int], Grid]  #: the closes and a setting: basis points held a day a line


class Window(NamedTuple):
    """A named run of days, `start` counted, `end` not."""

    name: str
    start: int
    end: int


@dataclass(frozen=True)
class Step:
    """One window: the setting taken (and whether any choice was made), the book of the years it
    was chosen on, and the window's own book."""

    name: str
    setting: int
    picked: bool
    chosen_on: judge_book.Book
    book: judge_book.Book


@dataclass(frozen=True)
class Walk:
    """Every window's step, the unseen windows as one book, and the window that earned least."""

    steps: tuple[Step, ...]
    joined: judge_book.Book
    worst: str


def _known(closes: Grid, window: Window) -> Grid:
    """The days a window's setting may be chosen on: those before its first day."""
    return closes[: window.start]


def _score(book: judge_book.Book) -> float:
    """A book's mean daily return."""
    return float(book.returns.mean())


def _middle(scores: Sequence[float]) -> int:
    """The index of the middle of the best stretch: the setting with the best worst score among
    itself and both neighbours; the first on a tie. Needs three scores or more."""
    stretch = [min(scores[i - 1 : i + 2]) for i in range(1, len(scores) - 1)]
    return 1 + stretch.index(max(stretch))


def _checked(closes: Grid, settings: Sequence[int], windows: Sequence[Window]) -> None:
    """Refuse settings that are not one or three or more ascending, and windows that are not days
    of the closes with a day before each, in order and apart."""
    if len(settings) == 2 or list(settings) != sorted(set(settings)) or not settings:
        raise ValueError(f"settings are one, or three or more ascending: {list(settings)}")
    if not windows:
        raise ValueError("no windows to walk")
    edge = 1
    for w in windows:
        if not (edge <= w.start < w.end <= len(closes)):
            raise ValueError(
                f"window {w.name} {w.start}-{w.end} is not after {edge} in {len(closes)}"
            )
        edge = w.end


def walk(
    closes: Grid,
    strategy: Strategy,
    settings: Sequence[int],
    windows: Sequence[Window],
    capital: int,
    costs: judge_book.Costs,
    how: judge_book.How = judge_book.AT_CLOSE,
) -> Walk:
    """Each window chosen on its past alone, and its book made from where the last window ended;
    `how` it trades on all the days, each book handed its own."""
    _checked(closes, settings, windows)
    steps: list[Step] = []
    gains: list[float] = []
    money = capital
    for w in windows:
        past, before = _known(closes, w), how.days(slice(w.start))
        books = [
            judge_book.run(past, strategy(past, s)[: len(past)], capital, costs, how=before)
            for s in settings
        ]
        pick = _middle([_score(b) for b in books]) if len(settings) > 1 else 0
        held = strategy(closes[: w.end], settings[pick])[w.start :]
        part = slice(w.start, w.end)
        book = judge_book.run(closes[part], held, money, costs, how=how.days(part))
        steps.append(Step(w.name, settings[pick], len(settings) > 1, books[pick], book))
        gains.append(book.equity[-1] / money)
        money = book.equity[-1]
    joined = judge_book.Book(
        tuple(e for s in steps for e in s.book.equity),
        np.concatenate([s.book.returns for s in steps]),
    )
    return Walk(tuple(steps), joined, steps[gains.index(min(gains))].name)
