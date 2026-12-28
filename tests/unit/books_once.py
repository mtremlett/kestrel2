"""A planted book run once, not again by each rung and each year walked that asks for it (RB-931).

A walk chooses each year's setting on the books of the years before it: twenty books a setting, each
the one before it and a year more; and one strategy's costs, luck and walk ask for the same book.
Here a walk's longest book of a setting is made first; a book asked for again, or the first days
of one, is given back while its prices, holdings, money and costs are the same; any other is run
as ever. No trust is asked that a book's first days do not hang on its later ones: `books_once`
answers one market with and without it and stops the test where one figure differs."""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from functools import cache
from typing import Any

import numpy as np
import pytest

from lab import judge_book, judge_final, judge_rung_walk, judge_walk
from lab.judge_book import Book, Costs, How
from lab.judge_walk import Grid, Strategy, Walk, Window
from lab.worlds import settings_market

KEPT = 40  #: the newest books held: over a walk's ten settings and its twenty years


class _Books:
    """The books last run, and the two functions that read them."""

    def __init__(self) -> None:
        self._run, self._walk = judge_book.run, judge_walk.walk
        self._kept: deque[tuple[Grid, Grid, int, Costs, Book]] = deque(maxlen=KEPT)

    def run(
        self,
        closes: Grid,
        weights: Grid,
        capital: int,
        costs: Costs,
        rates: Grid | None = None,
        open_: Any = None,
        splits: Grid | None = None,
        how: How | None = None,
    ) -> Book:
        """`judge_book.run`: the first days of a book kept of the very same account, else run. One
        with a rate, a shut day, a split or a way of its own to trade is never shared."""
        if any(own is not None for own in (rates, open_, splits, how)):
            return self._run(closes, weights, capital, costs, rates, open_, splits, how)
        n = len(closes)
        for prices, held, money, paid, book in self._kept:
            same = (capital, costs) == (money, paid) and np.array_equal(weights, held[:n])
            if same and np.array_equal(closes, prices[:n]):
                return Book(book.equity[:n], book.returns[:n], book.held[:n])
        book = self._run(closes, weights, capital, costs)
        book.returns.flags.writeable = False  #: shared, so nobody may change it
        self._kept.appendleft((closes.copy(), weights.copy(), capital, costs, book))
        return book

    def walk(
        self,
        closes: Grid,
        strategy: Strategy,
        settings: Sequence[int],
        windows: Sequence[Window],
        capital: int,
        costs: Costs,
    ) -> Walk:
        """`judge_walk.walk`, each setting's longest book asked for first."""
        past = closes[: windows[-1].start]
        for setting in settings:
            self.run(past, strategy(past, setting)[: len(past)], capital, costs)
        return self._walk(closes, strategy, settings, windows, capital, costs)


def _shared(patch: pytest.MonkeyPatch) -> None:
    books = _Books()
    patch.setattr(judge_book, "run", books.run)
    patch.setattr(judge_walk, "walk", books.walk)


def _figures() -> list[object]:
    """Every figure of one market's walk, and a strategy's final answer."""
    walk = judge_rung_walk.walked(settings_market(1, "change"))
    books = [b for s in walk.steps for b in (s.chosen_on, s.book)] + [walk.joined]
    told: list[object] = [walk.worst, *((s.name, s.setting, s.picked) for s in walk.steps)]
    told += [(b.equity, b.returns.tobytes(), b.held) for b in books]
    strategy, named = judge_final.crashed(0, 1.0, judge_final.SHORT_YEARS)
    return [*told, judge_final.asked(strategy, named, 0.25)]


@cache
def _alike() -> bool:
    """Whether they are the same shared and not; worked out once a process, on the code as it is."""
    with pytest.MonkeyPatch.context() as patch:
        alone = _figures()
        _shared(patch)
        return _figures() == alone


def books_once(patch: pytest.MonkeyPatch) -> None:
    """Every book from here to the patch's end is run once."""
    assert _alike(), "a book's first days hang on its later ones: nothing may be shared"
    _shared(patch)
