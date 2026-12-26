"""judge_told - WHAT IS SAID BESIDE A STRATEGY'S FINAL ANSWER, information and never a gate: its
worst fold (canon B6), and the largest account the volume of the lines it trades would carry.

Both are read from the one daily book every rung is asked of, at that book's own costs."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from itertools import combinations
from math import isfinite
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk.orders import LIQUIDITY
from desk.store import Bar
from lab import card_board, card_rows
from lab.card_board import CASH, MARKET
from lab.judge_book import Book
from lab.judge_holdings import Holdings
from lab.rung_cpcv import EMBARGO, HELD_OUT, STRETCHES, _split
from lab.worlds import YEAR

Grid = NDArray[np.int64]
IMPACT = 1.0  #: the square-root law's one constant: cost = IMPACT * sqrt(share) of notional


class Told(NamedTuple):
    """The two figures; one not made is None and its reason a fault, never left out."""

    worst_fold: float | None  #: a year's gain beyond cash, as a part of the account
    capacity: float | None  #: pounds of account, the strategy at its full size
    faults: tuple[str, ...]
    edge_gone: float | None = None  #: pounds of account at which costs take all of its gain

    def words(self) -> str:
        """The figures as the board's row says them, each fault named."""
        fold = "unread" if self.worst_fold is None else f"{self.worst_fold:+.2%} a year"
        pounds = "unread" if self.capacity is None else f"about {self.capacity:,.0f} pounds"
        gone = "unread" if self.edge_gone is None else f"about {self.edge_gone:,.0f} pounds"
        return f"; told: worst fold {fold}, capacity {pounds}, edge gone at {gone}" + "".join(
            f" ({fault})" for fault in self.faults
        )


def volumes(read: Sequence[Sequence[Bar]], days: Sequence[date]) -> Grid:
    """The shares each line traded each day, a day a row; 0 where none are recorded."""
    by_day = [{bar.day: int(bar.volume) for bar in bars} for bars in read]
    return np.array([[held.get(day, 0) for held in by_day] for day in days], dtype=np.int64)


def card_volumes(name: str, door: card_board.Door, days: Sequence[date]) -> Grid:
    """The same for a faithful card's own funds, in the order of `card_board.read`'s grid: read here
    because that file is under every frozen card's mark, and a figure only told unfreezes none."""
    asked = card_rows.one(name, card_rows.CARDS).lines
    funds = [MARKET, *(f for f in asked if f not in (MARKET, CASH)), CASH]
    return volumes([card_board._bars(door, fund, True) for fund in funds], days)


def told(h: Holdings, traded: Grid | None) -> Told:
    """Both figures of one strategy's own book, `traded` the day's volume of each of its lines."""
    try:
        book, _ = h.own_book()
    except ValueError as fault:  #: figures only told never stop the board: the fault is named
        return Told(None, None, (f"no book: {fault}",))
    worst, capacity = _worst_fold(book), None if traded is None else _capacity(book, traded)
    faults = ["folds: too few days held"] if worst is None else []
    if capacity is None:
        faults.append("capacity: no volume read")
    edge = None if traded is None else cost_capacity(book, np.array(h.closes), traded)
    return Told(worst, capacity, tuple(faults), edge)


def _worst_fold(book: Book) -> float | None:
    """The least mean gain of any two held-out sixths of the days from the first holding, cut as
    the cpcv rung cuts trades: a day in the embargo after a cut is purged where the cut is made."""
    on = np.array(book.held).any(axis=1)
    gains = book.returns[int(on.argmax()) :] if on.any() else book.returns[:0]
    n = len(gains)
    if n < EMBARGO or not np.isfinite(gains).all():
        return None
    cuts = [n * k // STRETCHES for k in range(1, STRETCHES)]
    spans = [
        (sum(c <= i - n // EMBARGO for c in cuts), sum(c <= i for c in cuts), Decimal(gain))
        for i, gain in enumerate(gains.tolist())
    ]
    outs = combinations(range(STRETCHES), HELD_OUT)
    return float(min(_split(out, spans).outside for out in outs)) * YEAR


def _capacity(book: Book, traded: Grid) -> float | None:
    """The account at which its worst trade is `LIQUIDITY` of its line's volume that day, shares
    growing with the account; a trade on a day with no volume recorded is not read."""
    legs = np.abs(np.diff(np.array(book.held), axis=0, prepend=0))
    day, line = np.nonzero((legs > 0) & (traded > 0))
    if not len(day):
        return None
    pounds = np.array(book.equity)[day] / 100
    most = float((pounds * float(LIQUIDITY) * traded[day, line] / legs[day, line]).min())
    return most if isfinite(most) else None


def cost_capacity(book: Book, closes: Grid, traded: Grid) -> float | None:
    """The account at which trades whose cost is their share of the day's volume's square root
    (`IMPACT` of the notional) take all of the mean daily gain after costs: nothing for a book
    with no gain. The cost grows as the root of the account, so the size goes as gain squared
    over volume. None where no trade has a volume recorded."""
    legs = np.abs(np.diff(np.array(book.held), axis=0, prepend=0))
    day, line = np.nonzero((legs > 0) & (traded > 0))
    if not len(day):
        return None
    pounds = np.array(book.equity)[day] / 100
    shares = legs[day, line]
    part = shares * closes[day, line] / 100 / pounds
    root = np.sqrt(shares / traded[day, line] / pounds)
    unit = float((part * IMPACT * root).sum()) / len(book.equity)
    gain = float(np.mean(book.returns))
    if not (isfinite(unit) and isfinite(gain)):
        return None
    return 0.0 if gain <= 0 else (gain / unit) ** 2
