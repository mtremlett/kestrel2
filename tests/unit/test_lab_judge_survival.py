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


def _own_fall(days: NDArray[np.float64], size: float) -> float:
    """The worst fall from its highest of an account that lived these days at this size."""
    path = np.cumprod(1 + size * days)
    return float((1 - path / np.maximum(np.maximum.accumulate(path), 1.0)).max())


@pytest.mark.parametrize(("run", "size"), [(60, 0.5), (250, 0.35)])
def test_a_slide_of_a_quarter_and_one_of_a_year_are_each_drawn_whole(
    monkeypatch: pytest.MonkeyPatch, run: int, size: float
) -> None:
    """Three slides of a tenth, each a quarter long or a year long: the size falls to what the runs
    of that length alone find, and is larger with them left out."""
    days = np.random.default_rng(1).standard_normal(2520) * 0.002 + 0.0004
    for k in range(3):
        first = int((k + 0.5) * 2520 / 3)
        noise = np.random.default_rng(k).standard_normal(run) * 0.002
        days[first : first + run] = noise - 0.1 / run
    assert judge_survival.size(_book(days), 0.15, 0.95, 10, 0, 1.0) == size
    others = tuple(n for n in judge_survival.LONG_RUNS if n != run)
    monkeypatch.setattr(judge_survival, "LONG_RUNS", others)
    without = judge_survival.size(_book(days), 0.15, 0.95, 10, 0, 1.0)
    assert without is not None and without > size


def test_no_size_is_named_at_which_the_books_own_past_broke_the_limit() -> None:
    """RB-1058: a book that gains, slides slowly for three years, and gains again. Its days drawn in
    runs of 20 break the slide up and named a size at which its own past fell far past 15%. The size
    named now keeps its own past inside, on 20 books of 20, and is no larger than the runs of 20
    alone gave. A steady book with a true yearly Sharpe of 1.0 keeps a size on all 20."""
    broke = 0
    for seed in range(20):
        rng = np.random.default_rng(seed)
        noise = rng.normal(0, 0.004, 10 * judge_survival.YEAR)
        slide = np.full(noise.size, 0.0006)
        slide[4 * judge_survival.YEAR : 7 * judge_survival.YEAR] = -0.0007
        days = noise - noise.mean() + slide
        drawn = judge_survival.calm(days)[judge_survival.days_drawn(days.size, 10, seed)]
        short = next(
            n / 20
            for n in range(20, 0, -1)
            if judge_survival.stays_inside(drawn * n / 20, 0.15, 0.95)
        )
        broke += _own_fall(days, short) > 0.15
        got = judge_survival.size(_book(days), 0.15, 0.95, 10, seed, 1.0)
        assert got is not None and got <= short and _own_fall(days, got) <= 0.15, (seed, got, short)
        steady = _book(rng.normal(1 / math.sqrt(252), 1.0, 20 * judge_survival.YEAR) * 0.005)
        assert judge_survival.size(steady, 0.15, 0.95, 10, seed, 1.0) is not None, seed
    assert broke == 20, broke
