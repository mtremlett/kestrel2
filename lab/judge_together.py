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

from lab import judge_book, judge_survival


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
