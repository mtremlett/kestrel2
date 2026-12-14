"""The size read of the one daily book (PLUMB 9b-i), against worked-out answers."""

from __future__ import annotations

import math

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_book, judge_survival


def _book(days: NDArray[np.float64]) -> judge_book.Book:
    """A planted account: only its daily returns are read."""
    return judge_book.Book((), days)


def test_tripled_swings_give_a_third_of_the_size_and_the_gain_is_halved_before_any_history_is_drawn(  # noqa: E501 - the check is named by the card
) -> None:
    """A book of one losing day repeated is worked out apart: half its loss, a year long, 15% limit;
    the loss not halved, on purpose, is another size, so it is caught. Tripled swings give about a
    third of the size in 20 of 20 books; the same seed, the same size."""
    sure = _book(np.full(40, -0.002))
    worked = math.floor(20 * (1 - 0.85 ** (1 / 252)) / 0.001) / 20
    assert judge_survival.size(sure, 0.15, 0.95, 1, 1, 1.0) == worked == 0.6
    assert math.floor(20 * (1 - 0.85 ** (1 / 252)) / 0.002) / 20 != worked
    for seed in range(20):
        days = np.random.default_rng(seed).normal(0.0004, 0.01, 750)
        wide = _book(0.0004 + 3 * (days - days.mean()) + (days.mean() - 0.0004))
        one = judge_survival.size(_book(days), 0.2, 0.9, 3, seed, 1.0)
        three = judge_survival.size(wide, 0.2, 0.9, 3, seed, 1.0)
        assert one is not None and three is not None
        assert one / 3 - 0.1 <= three <= one / 3 + 0.05  # a 5% step either way
        assert one == judge_survival.size(_book(days), 0.2, 0.9, 3, seed, 1.0)


def test_no_size_for_a_book_that_cannot_stay_inside_and_a_larger_limit_never_gives_less() -> None:
    """Five percent of a losing book still falls past 10%: no size; limits only raise the size."""
    assert judge_survival.size(_book(np.full(40, -0.02)), 0.1, 0.9, 2, 1, 1.0) is None
    days = np.random.default_rng(3).normal(0.0004, 0.01, 750)
    sizes = [
        judge_survival.size(_book(days), lim, 0.9, 3, 3, 1.0) or 0.0 for lim in (0.1, 0.2, 0.3, 0.5)
    ]
    assert sizes == sorted(sizes) and sizes[-1] > sizes[0]
    assert judge_survival.size(_book(np.full(40, 0.01)), 0.1, 0.9, 1, 1, 0.37) == 0.35
    with pytest.raises(ValueError, match="fractions"):
        judge_survival.size(_book(days), 1.5, 0.9, 3, 3, 1.0)
