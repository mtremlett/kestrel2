"""judge_market - WHAT IS LEFT of the daily book after the market and after its own lines.

Three figures: the book's link to the market (the slope of its days on the market's), what is left
of its mean day after that share and how many widened errors (the luck read's) it stands from
nothing, and the same after the strategy's own lines held equally. A line counts in that yardstick
from its first judged day to its last and on no other, so a rise before the rule could trade it
leaves every figure as it was. It sees the book, the market and the lines and nothing else of the
desk. The mark, the answers and the pass or refusal are another card's."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_luck


@dataclass(frozen=True)
class Line:
    """One line's daily returns over the book's days, judged from day `first` to day `last` (both
    counted, an index into the book's days)."""

    returns: NDArray[np.float64]
    first: int
    last: int


@dataclass(frozen=True)
class Read:
    """The link to the market, and what is left after the market's share and after the lines held
    equally: each a mean day and its widened errors from nothing."""

    link: float
    after_market: float
    after_market_errors: float
    after_lines: float
    after_lines_errors: float


@dataclass(frozen=True)
class Nothing:
    """A read that cannot be made, and why."""

    why: str


def _left(days: NDArray[np.float64]) -> tuple[float, float] | None:
    """The mean of `days` and its errors from nothing; None when the days do not move."""
    if len(days) < 3 or np.ptp(days) <= 1e-12 * float(np.abs(days).max()):
        return None
    return float(days.mean()), judge_luck.stand(days)


def read(book: judge_book.Book, market: NDArray[np.float64], lines: list[Line]) -> Read | Nothing:
    """The book beside its market and its own lines; each line must cover the book's days and be
    judged on days inside them, and each day must hold a line, else a ValueError names which."""
    days = len(book.returns)
    if len(market) != days:
        raise ValueError(f"market has {len(market)} days, the book {days}")
    held = np.zeros((len(lines), days), dtype=bool)
    stuff = np.zeros((len(lines), days))
    for i, line in enumerate(lines):
        if len(line.returns) != days or not 0 <= line.first <= line.last < days:
            raise ValueError(
                f"line {i}: {len(line.returns)} days, judged {line.first}..{line.last}"
            )
        held[i, line.first : line.last + 1] = True
        stuff[i] = line.returns
    if not held.any(axis=0).all():
        raise ValueError(f"day {int(np.argmin(held.any(axis=0)))} is judged on no line")
    shaken = market - market.mean()
    if float(shaken @ shaken) == 0.0:
        return Nothing("a market that does not move")
    link = float((book.returns - book.returns.mean()) @ shaken / (shaken @ shaken))
    yardstick = np.where(held, stuff, 0.0).sum(axis=0) / held.sum(axis=0)
    left = _left(book.returns - link * market)
    rest = _left(book.returns - yardstick)
    if left is None or rest is None:
        return Nothing("days that do not move")
    return Read(link, left[0], left[1], rest[0], rest[1])
