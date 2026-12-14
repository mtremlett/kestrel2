"""The held-together size cut (PLUMB 12b-i), against planted books."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_survival, judge_together


def _book(days: NDArray[np.float64]) -> judge_book.Book:
    """A planted account: only its daily returns are read."""
    return judge_book.Book((), days)


def test_books_that_move_together_are_cut_alike_until_their_joint_fall_fits_and_unpaired_days_are_caught(  # noqa: E501 - named by the card
) -> None:
    """Twin books are both cut and fall inside 15% together; opposed books are cut less; one
    book alone gets the size read's answer; days unpaired on purpose give a smaller cut."""
    gaps = []
    for seed in range(20):
        days = np.random.default_rng(seed).normal(0.0004, 0.01, 750)
        one, twin = _book(days), _book(days.copy())
        cut = judge_together.together([one, twin], (1.0, 1.0), 0.15, 0.9, 3, seed)
        assert cut is not None and cut.part < 1.0 and cut.sizes == (cut.part, cut.part)
        drawn = judge_survival.days_drawn(days.size, 3, seed + 1000)
        joint = judge_survival.calm(days)[drawn] * sum(cut.sizes)
        assert judge_survival.stays_inside(joint, 0.15, 0.8)
        apart = judge_together.together([one, _book(-days)], (1.0, 1.0), 0.15, 0.9, 3, seed)
        assert apart is not None and apart.part > cut.part
        shifted = _book(np.roll(days, 7))
        unpaired = judge_together.together([one, shifted], (1.0, 1.0), 0.15, 0.9, 3, seed)
        assert unpaired is not None and unpaired.part >= cut.part  # 5% steps can tie
        gaps.append(unpaired.part - cut.part)
        alone = judge_together.together([one], (1.0,), 0.15, 0.9, 3, seed)
        assert alone is not None and alone.sizes == (
            judge_survival.size(one, 0.15, 0.9, 3, seed, 1.0),
        )
        assert alone == judge_together.together([one], (1.0,), 0.15, 0.9, 3, seed)
    assert min(gaps) >= 0 and sum(gaps) > 0.3  # unpaired days are cut visibly less
    losing = _book(np.full(40, -0.02))
    assert judge_together.together([losing], (1.0,), 0.1, 0.9, 2, 1) is None
