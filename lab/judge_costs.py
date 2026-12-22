"""judge_costs - THE ACCOUNT'S GAIN WITH EVERY COST DOUBLED, read from the one daily book.

The book is made again with each cost of the desk's one schedule (commission, its floor, half
the spread) twice its size; the mean daily gain is the account's rise in pence over its days. It
sees the book and nothing else of the desk. The mark, the answers and the pass or refusal are
another card's."""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from lab import judge_book


@dataclass(frozen=True)
class Read:
    """The mean daily gain in pence at the schedule and at double, and how many times the schedule
    could be paid before the gain is gone (a straight line through the two books; 0 when the gain
    is already gone, infinite when doubling the costs does not lower it)."""

    gain: float
    doubled: float
    times: float


def _gain(book: judge_book.Book, capital: int) -> float:
    """The account's mean daily gain in pence: its rise over its days."""
    return (book.equity[-1] - capital) / len(book.equity)


def read(
    closes: NDArray[np.int64],
    weights: NDArray[np.int64],
    capital: int,
    costs: judge_book.Costs,
    rates: NDArray[np.int64] | None = None,
    open_: NDArray[np.bool_] | None = None,
    splits: NDArray[np.int64] | None = None,
    how: judge_book.How | None = None,
) -> Read:
    """The book of `weights`, traded as `how` says, at `costs` and again at twice every one."""
    twice = replace(
        costs,
        commission_bp=2 * costs.commission_bp,
        minimum=2 * costs.minimum,
        half_spread_bp=2 * costs.half_spread_bp,
    )
    single, double = (
        _gain(judge_book.run(closes, weights, capital, c, rates, open_, splits, how), capital)
        for c in (costs, twice)
    )
    if single <= 0:
        return Read(single, double, 0.0)
    paid = single - double
    return Read(single, double, 1 + single / paid if paid > 0 else float("inf"))
