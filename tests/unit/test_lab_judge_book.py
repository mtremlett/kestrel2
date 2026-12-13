"""The one daily account book (docs/PLAN.md, PLUMB 3b), against a plain calculation."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_book, worlds

CAPITAL = 1_000_000  #: pence, ten thousand pounds


def _market(seed: int) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    """Seeded prices in pence from a planted world, and seeded holdings, at most 90% invested."""
    world = worlds.make(seed, worlds.Plant(edge=0.5 if seed % 2 else None))
    closes = np.maximum(1, np.round(10_000 * np.exp(np.cumsum(world.returns.T, axis=0)))).astype(
        np.int64
    )
    held = np.random.default_rng(seed).integers(0, 2, closes.shape) * 900
    return closes, held.astype(np.int64)


def _plain(closes: NDArray[np.int64], held: NDArray[np.int64]) -> list[int]:
    """The account worked by hand: shares as dictionaries, money as exact fractions of a pound."""
    shares: dict[int, int] = {}
    cash = Fraction(CAPITAL)
    out: list[int] = []
    for day in range(len(closes)):
        px = {i: int(closes[day][i]) for i in range(closes.shape[1])}
        worth = cash + sum(n * px[i] for i, n in shares.items())
        for i in px:
            want = int(worth * int(held[day][i]) / 10_000 / px[i])  #: whole shares, rounded down
            move = (want - shares.get(i, 0)) * px[i]
            if move:
                size = abs(Decimal(move))
                fee = max(Decimal(100), (size * 5 / 10_000).quantize(1, ROUND_HALF_UP))
                fee += (size * 5 / 10_000).quantize(1, ROUND_HALF_UP)
                cash -= move + int(fee)
            shares[i] = want
        out.append(int(cash + sum(n * px[i] for i, n in shares.items())))
    return out


def test_the_one_daily_book_agrees_to_the_penny_with_a_separate_calculation() -> None:
    """PF22: one book for every rung, equal to the penny on every day of 20 seeded markets; a cost
    left out on purpose (the spread) is caught by the penny."""
    for seed in range(20):
        closes, held = _market(seed)
        book = judge_book.run(closes, held, CAPITAL, judge_book.Costs())
        assert list(book.equity) == _plain(closes, held), seed
        assert len(book.returns) == len(closes)
    spreadless = judge_book.run(closes, held, CAPITAL, judge_book.Costs(half_spread_bp=0))
    assert list(spreadless.equity) != _plain(closes, held)


def test_a_fall_before_the_sale_shows_on_its_days_never_on_the_day_of_sale() -> None:
    """PF23: a fall shows on its own days, and the sale day meets only costs."""
    closes = np.array([[100], [100], [50], [50], [50]], dtype=np.int64) * 100
    held = np.array([[9000], [9000], [9000], [0], [0]], dtype=np.int64)
    book = judge_book.run(closes, held, CAPITAL, judge_book.Costs())
    assert book.returns[2] < -0.4 and abs(book.returns[3]) < 0.001


def test_a_day_cannot_hold_more_than_the_account_nor_lose_over_all_of_it() -> None:
    """PF24: lines each given the whole capital are refused; no day loses over 100%."""
    closes = np.full((3, 2), 10_000, dtype=np.int64)
    with pytest.raises(ValueError, match="basis points"):
        judge_book.run(closes, np.full((3, 2), 10_000, dtype=np.int64), CAPITAL, judge_book.Costs())
    closes[1:] = 1  #: both lines collapse to a penny
    held = np.full((3, 2), 4_500, dtype=np.int64)
    assert (judge_book.run(closes, held, CAPITAL, judge_book.Costs()).returns > -1).all()
