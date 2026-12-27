"""The held-together size cut (PLUMB 12b-i), against planted books."""

from __future__ import annotations

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_book, judge_one_bet, judge_survival, judge_together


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


def test_two_weak_uncorrelated_edges_judge_better_as_one_book_than_either() -> None:
    """Two weak edges of different size that never move together: weights read from the first
    half only, the later half's Sharpe of the one book, over many histories, is above either
    alone; a book with a twin gets less against the large one than without."""
    seen = []
    for seed in range(40):
        rng = np.random.default_rng(seed)
        small = _book(rng.normal(0.0003, 0.005, 1000))
        large = _book(rng.normal(0.0006, 0.010, 1000))
        both = judge_together.one_book([small, large], 500)
        share = judge_together.weights([small, large], 500)
        assert share[0] > share[1] and abs(share.sum() - 1) < 1e-12
        seen.append(
            [
                float(b.returns[500:].mean() / b.returns[500:].std(ddof=1))
                for b in (both, small, large)
            ]
        )
    mean = np.mean(seen, axis=0)
    assert mean[0] > mean[1] + 0.01 and mean[0] > mean[2] + 0.01
    twin = _book(small.returns.copy())
    crowd = judge_together.weights([small, twin, large], 500)
    assert crowd[0] / crowd[2] < share[0] / share[1]


def test_a_book_that_moved_on_too_few_in_sample_days_is_refused_by_name_never_given_the_weight() -> (  # noqa: E501 - named by the card
    None
):
    """Root-blocker row 730: a book that moved on 3 of 500 in-sample days has a tiny spread and so
    took almost all of the one book; a spread read from under 20 moved days is no measure, so it is
    refused naming the book, while a book in the market one day in five is still weighted."""
    rng = np.random.default_rng(3)
    busy = _book(rng.normal(0.0005, 0.01, 1000))
    seasonal = np.zeros(1000)
    seasonal[::5] = rng.normal(0.001, 0.01, 200)
    share = judge_together.weights([busy, _book(seasonal)], 500)
    assert abs(share.sum() - 1) < 1e-12 and share.min() > 0
    rare = np.zeros(1000)
    rare[[10, 200, 400]] = 0.0001
    with pytest.raises(ValueError, match=r"book 1 moved on 3 of its 500 in-sample days"):
        judge_together.weights([busy, _book(rare)], 500)


def test_a_near_idle_book_is_refused_not_given_the_whole_weight() -> None:
    """A book moving a billionth a day beside two ordinary books is refused, never weighted."""
    rng = np.random.default_rng(7)
    ordinary = [_book(rng.normal(0.0004, 0.01, 300)) for _ in range(2)]
    idle = _book(rng.normal(0.0, 1e-9, 300))
    share = judge_together.weights(ordinary, 250)
    assert share.sum() == pytest.approx(1.0) and (share > 0.3).all()
    with pytest.raises(ValueError, match="barely moves"):
        judge_together.weights([*ordinary, idle], 250)


def test_strategies_that_are_one_bet_share_one_weight_and_each_names_its_nearest() -> None:
    """RB-790: copies of one strategy beside an unlike one take together the share one of them
    alone would, split evenly; a near twin is named as nearest at about 0.98, the unlike one's
    nearest is small, a still book names none and a short series is refused by its name."""
    rng = np.random.default_rng(11)
    small = rng.normal(0.0003, 0.005, 1000)
    large = rng.normal(0.0006, 0.010, 1000)
    twin = small + rng.normal(0.0, 0.001, 1000)
    alone = judge_together.weights([_book(small), _book(large)], 500)
    copies = judge_together.weights([*(_book(small.copy()) for _ in range(5)), _book(large)], 500)
    assert copies[:5].sum() == pytest.approx(alone[0], abs=1e-9)
    assert copies[:5] == pytest.approx(np.full(5, alone[0] / 5), abs=1e-9)
    pair = judge_together.weights([_book(small), _book(twin), _book(large)], 500)
    assert pair[:2].sum() == pytest.approx(alone[0], rel=0.05)
    near = judge_one_bet.nearest(
        {"a": small, "twin": twin, "other": large, "still": np.zeros(1000)}
    )
    assert near["a"][0] == "twin" and near["twin"][0] == "a"
    assert near["a"][1] == pytest.approx(0.98, abs=0.01)
    assert abs(near["other"][1]) < 0.1 and "still" not in near
    with pytest.raises(ValueError, match="twin"):
        judge_one_bet.nearest({"a": small, "twin": twin[:-1]})
