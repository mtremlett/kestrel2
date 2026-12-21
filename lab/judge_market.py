"""judge_market - WHAT IS LEFT of the daily book after the market and after its own lines.

Three figures: the book's link to the market (the slope of its days on the market's), what is left
of its mean day after that share and how many widened errors (the luck read's) it stands from
nothing, and the same beside the strategy's own lines held equally at the same risk
(`at_equal_risk`: his 21 Dec "make the market rung compare at equal risk"). A line counts in
that yardstick from its first judged day to its last and on no other, so a rise before the rule
could trade it leaves every figure as it was. It sees the book, the market and the lines and
nothing else of the desk. The mark, the answers and the pass or refusal are another card's."""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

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
    """The link to the market, and what is left after the market's share and beside the lines held
    equally at the same risk: each a mean day and its widened errors from nothing."""

    link: float
    after_market: float
    after_market_errors: float
    after_lines: float
    after_lines_errors: float


@dataclass(frozen=True)
class Nothing:
    """A read that cannot be made, and why."""

    why: str


SCALE_DAYS = 252  #: the days before a day that its risk is read on: one year
RECENT_DAYS = 5 * 252  #: the last five years, asked again alone of the two plain yardsticks
AVERAGE_DAYS = 200  #: the plain rule: the market held over its mean close of this many days


def _risk_before(days: NDArray[np.float64]) -> NDArray[np.float64]:
    """The standard deviation of the `SCALE_DAYS` before each day, from day `SCALE_DAYS` on."""
    windows = np.lib.stride_tricks.sliding_window_view(days[:-1], SCALE_DAYS)
    return np.asarray(windows.std(axis=1), dtype=np.float64)


def at_equal_risk(book: NDArray[np.float64], holding: NDArray[np.float64]) -> NDArray[np.float64]:
    """The book's days less the holding's, both over cash, at the same risk: each day the riskier
    of the two (each by its own year before that day, no later day read) is mixed with cash down to
    the steadier's, so nothing is scaled up and nothing borrowed. Anyone can hold less of the
    holding beside cash, so that mix is what a steadier book must beat (Modigliani and Modigliani,
    'Risk-Adjusted Performance', 1997); the holding at any steady exposure leaves nothing. Judged
    from a year after the book first moves; a day either side has no risk to set a scale by (all
    cash the year before) is on no side of the comparison. Empty when no day can be judged."""
    if len(book) != len(holding):
        raise ValueError(f"the holding has {len(holding)} days, the book {len(book)}")
    first = int(np.argmax(book != 0)) if book.any() else len(book)
    book, holding = book[first:], holding[first:]
    if len(book) <= SCALE_DAYS:
        return np.zeros(0)
    mine, theirs = _risk_before(book), _risk_before(holding)
    on = (mine > 0) & (theirs > 0)
    mine, theirs = mine[on], theirs[on]
    least = np.minimum(mine, theirs)
    own = least / mine * book[SCALE_DAYS:][on]
    left = own - least / theirs * holding[SCALE_DAYS:][on]
    left[np.abs(left) <= 1e-12 * float(np.abs(own).max(initial=0.0))] = 0.0  #: a sum's rounding
    return np.asarray(left, dtype=np.float64)


def over_average(market: NDArray[np.float64], known: NDArray[np.float64]) -> NDArray[np.float64]:
    """The 200-day rule's days: the market's own on a day whose close before (`known`) stood over
    the mean of the last `AVERAGE_DAYS` closes to it, else cash; charged nothing, so the rule a
    strategy must beat is never made easier by a cost we guessed."""
    if len(known) != len(market):
        raise ValueError(f"{len(known)} closes known before {len(market)} days")
    sums = np.cumsum(np.concatenate(([0.0], known)))
    mean = (sums[AVERAGE_DAYS:] - sums[:-AVERAGE_DAYS]) / AVERAGE_DAYS
    over = np.zeros(len(known), dtype=bool)
    over[AVERAGE_DAYS - 1 :] = known[AVERAGE_DAYS - 1 :] > mean
    return np.where(over, market, 0.0)


class Plain(NamedTuple):
    """What anyone can do with no strategy: the market's days, the lines held equally, both over
    cash, and the market's close known before each day (what the 200-day rule decides on)."""

    market: NDArray[np.float64]
    holding: NDArray[np.float64]
    known: NDArray[np.float64]


def beside_plain(book: NDArray[np.float64], plain: Plain) -> float | None:
    """The least errors the book stands past holding and past the 200-day rule, each at equal risk
    over every day and over the last five years alone; None when a day is no number."""
    if not all(np.isfinite(x).all() for x in (book, *plain)):
        return None
    late = slice(-(RECENT_DAYS + SCALE_DAYS), None)
    each = (plain.holding, over_average(plain.market, plain.known))
    return min(min(_beside(book, x), _beside(book[late], x[late])) for x in each)


def _beside(book: NDArray[np.float64], holding: NDArray[np.float64]) -> float:
    """The errors the book stands over the holding at equal risk; nothing where they are one."""
    got = _left(at_equal_risk(book, holding))
    return got[1] if got else 0.0


def _left(days: NDArray[np.float64]) -> tuple[float, float] | None:
    """The mean of `days` and its errors from nothing; None when the days do not move."""
    if len(days) < 3 or np.ptp(days) <= 1e-12 * float(np.abs(days).max()):
        return None
    return float(days.mean()), judge_luck.stand(days)


def _yardstick(lines: list[Line], days: int) -> NDArray[np.float64]:
    """The lines held equally, each on its judged days alone."""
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
    return np.asarray(np.where(held, stuff, 0.0).sum(axis=0) / held.sum(axis=0), dtype=np.float64)


def read(book: judge_book.Book, market: NDArray[np.float64], lines: list[Line]) -> Read | Nothing:
    """The book beside its market and its own lines; each line must cover the book's days and be
    judged on days inside them, and each day must hold a line, else a ValueError names which. A
    day that is no number is never read past: nothing is answered."""
    days = len(book.returns)
    if len(market) != days:
        raise ValueError(f"market has {len(market)} days, the book {days}")
    yardstick = _yardstick(lines, days)
    if not all(np.isfinite(x).all() for x in (book.returns, market, yardstick)):
        return Nothing("a day that is no number")
    shaken = market - market.mean()
    if float(shaken @ shaken) == 0.0:
        return Nothing("a market that does not move")
    link = float((book.returns - book.returns.mean()) @ shaken / (shaken @ shaken))
    left = _left(book.returns - link * market)
    rest = _left(at_equal_risk(book.returns, yardstick))
    if left is None or rest is None:
        return Nothing("days that do not move")
    return Read(link, left[0], left[1], rest[0], rest[1])
