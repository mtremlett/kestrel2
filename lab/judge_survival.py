"""judge_survival - THE SIZE THAT KEEPS THE WORST FALL INSIDE A LIMIT, from histories drawn again.

The daily book's days are drawn again in runs, so days that move together stay together, with the
average gain halved and the swings kept (a past gain is not trusted at full weight). Each history
lives the years asked; a size scales every day's return. The answer is the largest size, to the
next 5% down and never above the most the desk may hold, at which the worst fall of the account from
its highest stands inside the limit in at least the asked share of histories, or None, said plainly.
The same seed gives the same size. The limit, its record and the pass or refusal are another
card's."""

from __future__ import annotations

import numpy as np

from lab import judge_book

TWENTIETHS = 20  #: sizes are whole 20ths: 5% each
RUN_DAYS = 20  #: days drawn together
HISTORIES = 500
YEAR = 252  #: trading days in a year


def size(
    book: judge_book.Book, limit: float, share: float, years: int, seed: int, most: float
) -> float | None:
    """The largest size (a fraction of the account, a multiple of 5%, at most `most`) at which the
    worst fall stays within `limit` in `share` of histories drawn again over `years`, else None."""
    if not 0 < limit < 1 or not 0 < share <= 1 or years < 1:
        raise ValueError(
            f"limit and share must be fractions, years at least 1: {limit} {share} {years}"
        )
    days = book.returns
    if days.size == 0:
        raise ValueError("the book has no days to draw again")
    calm = (days - days.mean()) + days.mean() / 2
    count, run = years * YEAR, min(RUN_DAYS, days.size)
    starts = np.random.default_rng(seed).integers(0, days.size, (HISTORIES, -(-count // run)))
    drawn = calm[(starts[:, :, None] + np.arange(run)) % days.size].reshape(HISTORIES, -1)[
        :, :count
    ]
    for step in range(int(most * TWENTIETHS + 1e-9), 0, -1):
        path = np.cumprod(1 + drawn * (step / TWENTIETHS), axis=1)
        peak = np.maximum(np.maximum.accumulate(path, axis=1), 1.0)
        if np.mean(np.max(1 - path / peak, axis=1) <= limit) >= share:
            return step / TWENTIETHS
    return None
