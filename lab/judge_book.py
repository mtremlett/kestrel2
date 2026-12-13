"""judge_book - THE ONE DAILY ACCOUNT BOOK: what a strategy holds each day becomes one series of
the account's daily returns after costs, in whole pence, idle money in cash, never over-invested.

Each session's holdings are traded at that session's close, whole shares, each trade charged its
costs; the account is marked to the close, so a fall before a sale shows on the days it happened.
Every rung of the new ladder reads this book alone (DECISIONS, 13 Dec: one daily account)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

FULL = 10_000  #: whole account, in basis points of the account


@dataclass(frozen=True)
class Costs:
    """What one trade costs, in pence: a commission with a floor, and half the spread."""

    commission_bp: int = 5
    minimum: int = 100
    half_spread_bp: int = 5

    def of(self, traded: int) -> int:
        """The pence charged for a trade of `traded` pence, each part rounded half up."""
        commission = max(self.minimum, (traded * self.commission_bp + FULL // 2) // FULL)
        return commission + (traded * self.half_spread_bp + FULL // 2) // FULL


@dataclass(frozen=True)
class Book:
    """The account's equity at each close in pence, and each day's return after costs."""

    equity: tuple[int, ...]
    returns: NDArray[np.float64]


def run(closes: NDArray[np.int64], weights: NDArray[np.int64], capital: int, costs: Costs) -> Book:
    """The account of `capital` pence holding, at each close, `weights` (basis points of the account
    a line, `closes` its prices in pence) in whole shares; refused when a day holds over the whole
    account or the money to buy it is not there."""
    if closes.shape != weights.shape or closes.ndim != 2 or (closes < 1).any():
        raise ValueError(f"closes and weights must be one grid of days by lines: {closes.shape}")
    shares = np.zeros(closes.shape[1], dtype=np.int64)
    cash, equity = capital, []
    for day, (price, weight) in enumerate(zip(closes, weights, strict=True)):
        if (weight < 0).any() or int(weight.sum()) > FULL:
            raise ValueError(f"day {day} holds {int(weight.sum())} of {FULL} basis points")
        worth = cash + int((shares * price).sum())
        target = worth * weight // (FULL * price)
        trade = (target - shares) * price
        cash -= int(trade.sum()) + sum(costs.of(abs(int(t))) for t in trade if t)
        if cash < 0:
            raise ValueError(f"day {day} is over-invested by {-cash} pence")
        shares = target
        equity.append(cash + int((shares * price).sum()))
    prior = [capital, *equity[:-1]]
    return Book(tuple(equity), np.array([e / p - 1 for e, p in zip(equity, prior, strict=True)]))
