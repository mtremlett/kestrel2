"""judge_holdings - one strategy's own holdings as the board hands them to every rung's file."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_strategies
from lab.judge_rung import BOOK_PENCE

AT_MONTH_ENDS_TAIL = " at month ends"  #: a name's tail asking for its author's month-end form


class Holdings(NamedTuple):
    """A strategy by name, the closes it is judged on (the cash fund last) and their days."""

    name: str
    closes: NDArray[np.int64]
    days: tuple[date, ...]

    def held(self) -> NDArray[np.int64]:
        """The shares the strategy holds in each line on each day."""
        base = self.name.removesuffix(AT_MONTH_ENDS_TAIL)
        if base == self.name:
            return judge_strategies.held(self.name, self.closes)
        if base not in judge_strategies.THE_FOUR:
            raise ValueError(f"{self.name}: only the four are held at month ends")
        if not self.days:
            raise ValueError(f"{self.name}: needs the sessions' own days, one a close, rising")
        dates = np.array(self.days, dtype="datetime64[D]")
        return judge_strategies.held(base, self.closes, dates)

    def own_book(self) -> tuple[judge_book.Book, int]:
        """Its daily book, the part of the account it asks no line to hold, and no more than no line
        holds (one may stand over its ask), paid the cash fund's (the last line's) daily gain,
        less that same gain on the whole account; and its trades: the days its
        holdings changed. So cash alone comes out at nothing, a full book is paid nothing."""
        closes = self.closes
        held = self.held()
        book = judge_book.run(closes, held, BOOK_PENCE, judge_book.Costs())
        cash = np.zeros(len(closes))
        cash[1:] = closes[1:, -1] / closes[:-1, -1] - 1
        idle = np.zeros(len(closes))
        within = (np.array(book.held) * closes).sum(axis=1) / np.array(book.equity)
        used = np.maximum(held.sum(axis=1) / judge_book.FULL, within)
        idle[1:] = 1 - used[:-1]  #: overnight, from the last close
        shares = book.held
        trades = sum(a != b for a, b in zip(shares[1:], shares[:-1], strict=True)) + any(shares[0])
        return replace(book, returns=book.returns + idle * cash - cash), int(trades)
