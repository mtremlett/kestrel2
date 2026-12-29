"""real_bets - HOW MANY DIFFERENT BETS a pot of books really holds, today and in a crash

Real bets are the number of books over one plus, for each book after the first, the average
correlation of every pair's daily returns over all the days given. An average under nothing counts
as nothing, so real bets are never more than the books. In a crash books move together, so the same
sum is made with the average at `CRASH`, or at today's when that is higher. It is told, never a
vote."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray

CRASH = 0.70  #: the least average correlation a crash is counted at


def real_bets(books: Mapping[str, NDArray[np.float64]]) -> tuple[float, float]:
    """The real bets of `books` (daily returns by name) today and in a crash."""
    for name, days in books.items():
        if np.ptp(days) == 0:
            raise ValueError(f"the book {name} never moves, so it has no correlation")
    count = len(books)
    average = 0.0
    if count > 1:
        pairs = np.corrcoef(np.array(list(books.values())))[np.triu_indices(count, 1)]
        average = max(float(pairs.mean()), 0.0)
    today, crash = (count / (1 + (count - 1) * rho) for rho in (average, max(average, CRASH)))
    return today, crash
