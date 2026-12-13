"""The luck read of the one daily book (PLUMB 5a-i), against a separate calculation."""

from __future__ import annotations

from math import floor, sqrt

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_book, judge_luck

CASH = 0.0001


def _book(returns: list[float] | NDArray[np.float64]) -> judge_book.Book:
    """A book of these daily returns."""
    return judge_book.Book((), np.array(returns, dtype=np.float64))


def _books() -> list[list[float]]:
    """Twenty planted books: ten of independent days, five of days that move together, five of
    days that swing against each other."""
    rng = np.random.default_rng(7)
    out = []
    for i in range(20):
        noise, n = rng.normal(0.0004, 0.01, 300 + 7 * i), 300 + 7 * i
        phi = 0.0 if i < 10 else (0.6 if i < 15 else -0.6)
        day = [float(noise[0])]
        for e in noise[1:]:
            day.append(phi * day[-1] + float(e))
        out.append(day[:n])
    return out


def _separate(returns: list[float], widen: bool = True) -> float:
    """The figure worked in plain lists and loops."""
    x = [r - CASH for r in returns]
    n = len(x)
    mean = sum(x) / n
    d = [v - mean for v in x]
    g0 = sum(v * v for v in d) / n
    lags = min(n - 1, floor(4 * (n / 100) ** (2 / 9)))
    total = 1.0
    for k in range(1, lags + 1):
        total += 2 * (1 - k / (lags + 1)) * sum(d[i] * d[i - k] for i in range(k, n)) / n / g0
    return mean / sqrt(g0 * (max(1.0, total) if widen else 1.0) / n)


def _figure(returns: list[float] | NDArray[np.float64]) -> float:
    """The module's figure for a book of 5 trades."""
    got = judge_luck.read(_book(returns), CASH, 5, 2.0)
    assert isinstance(got, judge_luck.Read)
    return got.figure


def test_the_mean_day_over_its_widened_error_equals_the_separate_calculation_and_is_never_narrowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Twenty books equal the separate figure; moving together lowers it, swinging against never
    raises it; tripled swings give the same; with the widening taken out the equality fails."""
    books = _books()
    for i, b in enumerate(books):
        assert _figure(b) == pytest.approx(_separate(b), rel=1e-6)
        assert abs(_figure(b)) <= abs(_separate(b, widen=False)) * (1 + 1e-9)
        assert _figure(CASH + 3 * (np.array(b) - CASH)) == pytest.approx(_figure(b), rel=1e-9)
        if 10 <= i < 15:
            assert abs(_figure(b)) < abs(_separate(b, widen=False)) * 0.9
    monkeypatch.setattr(judge_luck, "_widening", lambda _: 1.0)
    assert any(_figure(b) != pytest.approx(_separate(b), rel=1e-6) for b in books[10:15])


def test_a_book_that_never_moves_or_holds_under_two_trades_has_nothing_to_judge() -> None:
    """Nothing to judge is said by name, and the years to a mark follow the figure's square."""
    assert isinstance(judge_luck.read(_book([CASH] * 50), CASH, 5, 2.0), judge_luck.Nothing)
    assert isinstance(judge_luck.read(_book(_books()[0]), CASH, 1, 2.0), judge_luck.Nothing)
    up = [r + 0.003 for r in _books()[0]]
    got = judge_luck.read(_book(up), CASH, 5, 2 * _figure(up))
    assert isinstance(got, judge_luck.Read)
    assert got.years == pytest.approx(4 * len(up) / 252)
