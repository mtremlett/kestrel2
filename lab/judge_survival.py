"""judge_survival - THE SIZE THAT KEEPS THE WORST FALL INSIDE A LIMIT, from histories drawn again.

The daily book's days are drawn again in runs, so days that move together stay together, with the
average gain halved and the swings kept (a past gain is not trusted at full weight). Each history
lives the years asked; a size scales every day's return. The answer is the largest size, to the
next 5% down and never above the most the desk may hold, at which the worst fall of the account from
its highest stands inside the limit in at least the asked share of histories, or None, said plainly.
The days are drawn three times, in runs of a month, a quarter and a year, for short runs break up a
slide of years; the smallest size of the three stands, and never one at which the book's own days,
as they came and with their whole gain, broke the limit (RB-1058). The same seed gives the same
size. The limit, its record and the pass or refusal are another card's."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab import judge_book

TWENTIETHS = 20  #: sizes are whole 20ths: 5% each
RUN_DAYS = 20  #: days drawn together
LONG_RUNS = (60, 250)  #: and drawn again in these, so a slide of a quarter or a year stays whole
HISTORIES = 500
YEAR = 252  #: trading days in a year


def size(
    book: judge_book.Book, limit: float, share: float, years: int, seed: int, most: float
) -> float | None:
    """The largest size (a fraction of the account, a multiple of 5%, at most `most`) at which the
    worst fall stays within `limit` in the book's own past and in `share` of the histories drawn
    again over `years` in runs of each length, else None."""
    if not 0 < limit < 1 or not 0 < share <= 1 or years < 1:
        raise ValueError(
            f"limit and share must be fractions, years at least 1: {limit} {share} {years}"
        )
    days = book.returns
    if days.size == 0:
        raise ValueError("the book has no days to draw again")
    asked = [(days[None, :], 1.0)]  #: its own past, which must stay inside whole
    asked += [
        (calm(days)[days_drawn(days.size, years, seed, run)], share)
        for run in (RUN_DAYS, *LONG_RUNS)
    ]
    for step in range(int(most * TWENTIETHS + 1e-9), 0, -1):
        if all(stays_inside(lived * (step / TWENTIETHS), limit, of) for lived, of in asked):
            return step / TWENTIETHS
    return None


def calm(days: NDArray[np.float64]) -> NDArray[np.float64]:
    """The days with the average gain halved and the swings kept."""
    return np.asarray((days - days.mean()) + days.mean() / 2, dtype=np.float64)


def days_drawn(available: int, years: int, seed: int, together: int = RUN_DAYS) -> NDArray[np.intp]:
    """Which day each drawn history takes on each of its days: runs of `together` days, wrapping
    round."""
    count, run = years * YEAR, min(together, available)
    starts = np.random.default_rng(seed).integers(0, available, (HISTORIES, -(-count // run)))
    return ((starts[:, :, None] + np.arange(run)) % available).reshape(HISTORIES, -1)[:, :count]


def stays_inside(histories: NDArray[np.float64], limit: float, share: float) -> bool:
    """Whether the worst fall from the highest stays within `limit` in `share` of the histories."""
    path = np.cumprod(1 + histories, axis=1)
    peak = np.maximum(np.maximum.accumulate(path, axis=1), 1.0)
    return bool(np.mean(np.max(1 - path / peak, axis=1) <= limit) >= share)
