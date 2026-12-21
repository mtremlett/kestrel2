"""judge_holdings - one strategy's own holdings as the board hands them to every rung's file."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_strategies
from lab.judge_rung import BOOK_PENCE


class Holdings(NamedTuple):
    """A strategy by name, the closes it is judged on (the cash fund last) and their days."""

    name: str
    closes: NDArray[np.int64]
    days: tuple[date, ...]

    def held(self) -> NDArray[np.int64]:
        """The shares the strategy holds in each line on each day."""
        return judge_strategies.held(self.name, self.closes)

    def own_book(self) -> tuple[judge_book.Book, int]:
        """Its daily book, the part of the account it asks no line to hold paid the cash fund's (the
        last line's) daily gain, less that same gain on the whole account; and its trades: the days
        its holdings changed. So cash alone comes out at nothing, a full book is paid nothing."""
        closes = self.closes
        held = self.held()
        book = judge_book.run(closes, held, BOOK_PENCE, judge_book.Costs())
        cash = np.zeros(len(closes))
        cash[1:] = closes[1:, -1] / closes[:-1, -1] - 1
        idle = np.zeros(len(closes))
        idle[1:] = 1 - held[:-1].sum(axis=1) / judge_book.FULL  #: overnight, from the last close
        shares = book.held
        trades = sum(a != b for a, b in zip(shares[1:], shares[:-1], strict=True)) + any(shares[0])
        return replace(book, returns=book.returns + idle * cash - cash), int(trades)
