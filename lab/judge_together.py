"""judge_together - ONE SIZE CUT FOR STRATEGIES WHOSE DAYS ARE DRAWN AGAIN SIDE BY SIDE.

Each strategy inside the limit alone says nothing of them together. Whole days are drawn again in
runs as the size read draws them, every strategy's day with the others' of that day, so books that
move together fall together. Every size is cut by the same part, in 5% steps of itself, until the
joint account's worst fall stays inside the limit in the asked share of histories. The answer is the
cut sizes and the part, never a size above the one given, or None, said plainly. The same seed gives
the same answer. The pass or refusal at the limit is another card's."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_one_bet, judge_survival

MOVED_DAYS_NEEDED = 20
SPREAD_FLOOR = 1e-6


class Cut(NamedTuple):
    """The sizes after the cut, and the part of each size kept."""

    sizes: tuple[float, ...]
    part: float


def together(
    books: Sequence[judge_book.Book],
    sizes: Sequence[float],
    limit: float,
    share: float,
    years: int,
    seed: int,
) -> Cut | None:
    """Every size cut by the largest part (a multiple of 5%) at which the books held together stay
    within `limit` in `share` of histories drawn again over `years`, else None."""
    if not 0 < limit < 1 or not 0 < share <= 1 or years < 1:
        raise ValueError(
            f"limit and share must be fractions, years at least 1: {limit} {share} {years}"
        )
    if not books or len(books) != len(sizes) or any(size < 0 for size in sizes):
        raise ValueError(f"one size, not below nothing, for each book: {len(books)} {sizes}")
    length = books[0].returns.size
    if length == 0 or any(book.returns.size != length for book in books):
        raise ValueError("the books must share the same days, and have some to draw again")
    which = judge_survival.days_drawn(length, years, seed)
    each = [
        judge_survival.calm(book.returns)[which] * size
        for book, size in zip(books, sizes, strict=True)
    ]
    joint = np.sum(each, axis=0)
    for step in range(judge_survival.TWENTIETHS, 0, -1):
        if judge_survival.stays_inside(joint * (step / judge_survival.TWENTIETHS), limit, share):
            part = step / judge_survival.TWENTIETHS
            return Cut(tuple(size * part for size in sizes), part)
    return None


def weights(books: Sequence[judge_book.Book], insample: int) -> NDArray[np.float64]:
    """Each book's share of the combined book, from its first `insample` days alone: the less it
    moves the more it gets, and the more it moves with the others the less (shares sum to 1).
    Books that are one bet (`judge_one_bet.groups`) take together one share, split evenly."""
    days = np.array([book.returns[:insample] for book in books])
    if days.ndim != 2 or days.shape[0] < 1 or days.shape[1] < 2:
        raise ValueError(f"every book needs at least two in-sample days: {insample}")
    moved = (days != 0).sum(axis=1)
    for number, count in enumerate(moved):
        if count < MOVED_DAYS_NEEDED:
            raise ValueError(
                f"book {number} moved on {count} of its {days.shape[1]} in-sample days: "
                f"under {MOVED_DAYS_NEEDED} is too few for a spread to weigh it by"
            )
    spread = days.std(axis=1, ddof=1)
    for number, size in enumerate(spread):
        if size < SPREAD_FLOOR:
            raise ValueError(
                f"book {number} barely moves (daily spread {size:.3g}, under {SPREAD_FLOOR}): "
                "it cannot be weighted by how much it moves"
            )
    named = {str(number): row for number, row in enumerate(days)}
    bets = [[int(name) for name in group] for group in judge_one_bet.groups(named)]
    lead = [group[0] for group in bets]
    apart = np.zeros(len(lead))
    if len(lead) > 1:
        link = np.corrcoef(days[lead])
        apart = np.clip((link.sum(axis=1) - 1) / (len(lead) - 1), 0.0, None)
    raw = 1 / (spread[lead] * (1 + apart))
    share = np.zeros(len(books))
    for group, bet in zip(bets, raw / raw.sum(), strict=True):
        share[group] = bet / len(group)
    return share


def one_book(books: Sequence[judge_book.Book], insample: int) -> judge_book.Book:
    """The books as one: every day the weighted sum of their returns, the weights read from the
    first `insample` days only, so the later days judge it out of sample like any other book."""
    length = books[0].returns.size
    if any(book.returns.size != length for book in books):
        raise ValueError("the books must share the same days to be one book")
    share = weights(books, insample)
    days = np.tensordot(share, np.array([book.returns for book in books]), axes=1)
    return judge_book.Book((), days)
