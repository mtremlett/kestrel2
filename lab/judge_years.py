"""judge_years - EACH WHOLE CALENDAR YEAR'S GAIN AND ITS ERROR, from the daily book.

A year's gain is its days' returns compounded; its error figure is how many plain errors that gain
stands from nothing (the sum of its daily returns over their spread times the root of the days).
A year is whole when the book's days run from its first week to its last (a first day by 7 January,
a last on or after 24 December, no hole over ten days); a part year at either end is named and
never counted as whole. The last five whole years, each the year after the one before, are read
together as one span. It sees the book and nothing else of the desk.
The mark, the answers and the pass or refusal are another card's."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import sqrt

import numpy as np
from numpy.typing import NDArray

from lab import judge_book

LAST_YEARS = 5  #: how many whole years are read together
LATEST_FIRST = (1, 7)  #: a whole year's first day is no later than this month and day
EARLIEST_LAST = (12, 24)  #: and its last day no earlier than this
LONGEST_GAP = 10  #: and no two held days of the year are further apart, in calendar days


@dataclass(frozen=True)
class Span:
    """Days of a book: their compounded gain, and how many plain errors it stands from nothing
    (`None` when the days do not move, or fewer than two)."""

    days: int
    gain: float
    errors: float | None


@dataclass(frozen=True)
class Year:
    """One calendar year held in the book, whole or a part."""

    year: int
    whole: bool
    span: Span


@dataclass(frozen=True)
class Read:
    """Every year the book touches in order, the last five whole years together (`None` while the
    book holds fewer than five), and how many whole years there are."""

    years: tuple[Year, ...]
    last_five: Span | None
    whole: int


def _span(returns: NDArray[np.float64]) -> Span:
    """The compounded gain of these daily returns and its distance from nothing in errors."""
    gain = float(np.prod(1.0 + returns) - 1.0)
    spread = float(returns.std(ddof=1)) if len(returns) > 1 else 0.0
    errors = float(returns.sum()) / (spread * sqrt(len(returns))) if spread > 1e-12 else None
    return Span(len(returns), gain, errors)


def read(book: judge_book.Book, days: tuple[date, ...]) -> Read:
    """The years of `book`, one date a daily return, refused when the dates do not match the
    returns or do not run forward."""
    if len(days) != len(book.returns):
        raise ValueError(f"{len(days)} dates for {len(book.returns)} daily returns")
    if any(a >= b for a, b in zip(days, days[1:], strict=False)):
        raise ValueError("the book's dates must run strictly forward")
    years, wholes = [], []
    for year in sorted({d.year for d in days}):
        mine = np.array([d.year == year for d in days])
        held = [d for d in days if d.year == year]
        whole = (
            (held[0].month, held[0].day) <= LATEST_FIRST
            and (
                held[-1].month,
                held[-1].day,
            )
            >= EARLIEST_LAST
            and all((b - a).days <= LONGEST_GAP for a, b in zip(held, held[1:], strict=False))
        )
        span = _span(book.returns[mine])
        years.append(Year(year, whole, span))
        if whole:
            wholes.append((year, mine))
    five = None
    tail = wholes[-LAST_YEARS:]
    if len(tail) == LAST_YEARS and tail[-1][0] - tail[0][0] == LAST_YEARS - 1:
        five = _span(book.returns[np.any([m for _, m in tail], axis=0)])
    return Read(tuple(years), five, len(wholes))
