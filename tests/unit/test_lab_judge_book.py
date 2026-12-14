"""The one daily account book (docs/PLAN.md, PLUMB 3b), against a plain calculation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_book, worlds

CAPITAL = 1_000_000  #: pence, ten thousand pounds


@dataclass(frozen=True)
class Hard:
    """The hard days: each line's rate, the days its market sat, and its splits."""

    rates: NDArray[np.int64]
    open: NDArray[np.bool_]
    splits: NDArray[np.int64]


def _hard(seed: int, closes: NDArray[np.int64]) -> tuple[NDArray[np.int64], Hard]:
    """Lines 5-9 in dollars at a drifting rate, a bank holiday for all and a wander of their own,
    and a two-for-one split of line 2 on day 100 (its price halved from then)."""
    rng = np.random.default_rng(seed)
    days, lines = closes.shape
    rates = np.full(closes.shape, 1_000_000, dtype=np.int64)
    rates[:, 5:] = 790_000 + rng.integers(-20_000, 20_000, (days, 5))
    sat = np.ones(closes.shape, dtype=np.bool_)
    sat[rng.integers(1, days, 12)] = False
    sat[:, 5:] &= rng.random((days, 5)) > 0.02
    splits = np.ones(closes.shape, dtype=np.int64)
    splits[100:101, 2], sat[100, 2] = 2, True
    closes = closes.copy()
    closes[100:, 2] //= 2
    return closes, Hard(rates, sat, splits)


def _market(seed: int) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    """Seeded prices in pence from a planted world, and seeded holdings, at most 90% invested."""
    world = worlds.make(seed, worlds.Plant(edge=0.5 if seed % 2 else None))
    closes = np.maximum(1, np.round(10_000 * np.exp(np.cumsum(world.returns.T, axis=0)))).astype(
        np.int64
    )
    held = np.random.default_rng(seed).integers(0, 2, closes.shape) * 900
    return closes, held.astype(np.int64)


def _plain(
    closes: NDArray[np.int64], held: NDArray[np.int64], hard: Hard | None = None
) -> list[int]:
    """The account worked by hand: shares as dictionaries, money as exact fractions of a pound; a
    unit's pounds each day at that day's rate, a shut market's last close, a split's new shares."""
    shares: dict[int, int] = {}
    cash = Fraction(CAPITAL)
    seen: dict[int, int] = {}
    out: list[int] = []
    for day in range(len(closes)):
        for i in range(closes.shape[1]):
            if hard is None or hard.open[day][i]:
                seen[i] = int(closes[day][i])
            shares[i] = shares.get(i, 0) * (1 if hard is None else int(hard.splits[day][i]))
        rate = {i: 1_000_000 if hard is None else int(hard.rates[day][i]) for i in seen}
        px = {i: seen[i] * rate[i] // 1_000_000 for i in seen}
        worth = cash + sum(n * px.get(i, 0) for i, n in shares.items())
        for i in px:
            shut = hard is not None and not hard.open[day][i]
            want = (
                shares[i]
                if shut
                else (int(worth * int(held[day][i]) / 10_000 / px[i]) if px[i] else 0)
            )
            move = (want - shares[i]) * px[i]
            if move:
                size = abs(Decimal(move))
                fee = max(Decimal(100), (size * 5 / 10_000).quantize(1, ROUND_HALF_UP))
                fee += (size * 5 / 10_000).quantize(1, ROUND_HALF_UP)
                cash -= move + int(fee)
            shares[i] = want
        out.append(int(cash + sum(n * px.get(i, 0) for i, n in shares.items())))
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


def test_an_account_fully_invested_keeps_back_what_its_trades_cost_on_any_day() -> None:
    """All of the account in one line, then in another, every market open: the money for the costs
    is kept back, never over-invested, whatever the price; with no costs all of it is held."""
    held = np.array([[0, 0], [10_000, 0], [0, 10_000], [0, 10_000], [5_001, 4_999]], dtype=np.int64)
    for price in (10_000, 100, 7):
        flat = np.full(held.shape, price, dtype=np.int64)
        book = judge_book.run(flat, held, CAPITAL, judge_book.Costs())
        assert CAPITAL * 0.99 < book.equity[-1] < CAPITAL, price
        risen = flat.copy()
        risen[2:] *= 2  #: the first line doubles on the day it is sold, the second as it is bought
        kept = judge_book.run(risen, held, CAPITAL, judge_book.Costs()).equity
        assert 1.98 * CAPITAL < kept[-1] < 2 * CAPITAL, price
        assert judge_book.run(flat, held, CAPITAL, judge_book.Costs(0, 0, 0)).equity == (
            (CAPITAL,) * len(held)
        )


def _book(
    closes: NDArray[np.int64], held: NDArray[np.int64], hard: Hard | None = None
) -> judge_book.Book:
    """The book of the holdings, on the hard days if given."""
    extra = (hard.rates, hard.open, hard.splits) if hard else ()
    return judge_book.run(closes, held, CAPITAL, judge_book.Costs(), *extra)


def test_the_book_is_right_across_currencies_holidays_splits_deaths_and_copies() -> None:
    """PF25 a holiday keeps its close and its holding, the sale waits for the next sitting; PF26 a
    day with no rate is named; PF27 dollars are pounds at the day's rate before any cost; PF28 a
    split day is charged on the trade, never the extra shares; PF29 a line that dies has its loss in
    the book, 20 of 20; ten copies read within 1% of one line, and a gain paid before the holding
    began earns no more than none."""
    for seed in range(20):
        closes, held = _market(seed)
        closes, hard = _hard(seed, closes)
        assert list(_book(closes, held, hard).equity) == _plain(closes, held, hard), seed
        dies = closes.copy()
        dies[200:, 3] = 0
        alone = np.zeros(closes.shape, dtype=np.int64)
        alone[:, 3] = 4_500
        dead = _book(dies, alone).equity
        assert dead[-1] < 0.6 * dead[199], seed
        asks = np.ones((300, 10), dtype=np.bool_)
        taken = judge_book.take(asks, 1)  #: ten copies ask for one place: the first is taken
        assert (taken[:, 0] == 9_000).all() and int(taken.sum()) == 300 * 9_000
        big, cheap, line = 1_000 * CAPITAL, judge_book.Costs(0, 0, 5), closes[:300, :1]
        one = judge_book.run(line, taken[:, :1], big, cheap)
        ten = judge_book.run(line.repeat(10, axis=1), judge_book.take(asks, 10), big, cheap)
        assert abs(ten.equity[-1] / one.equity[-1] - 1) < 0.01, seed
        late = np.zeros(closes.shape, dtype=np.int64)
        late[1:] = np.where(np.diff(closes, axis=0) > 0, 900, 0)
        assert _book(closes, late).returns.mean() <= 0, seed
    flat = np.full((3, 2), 10_000, dtype=np.int64)
    split = np.array([[1, 1], [2, 1], [1, 1]], dtype=np.int64)
    halved = flat.copy()
    halved[1:, 0] = 5_000
    held = np.full((3, 2), 4_000, dtype=np.int64)
    rates = np.full((3, 2), 1_000_000, dtype=np.int64)
    sat = np.ones((3, 2), dtype=np.bool_)
    rotate = np.array([[9_000, 0], [0, 9_000], [0, 9_000]], dtype=np.int64)
    shut = np.array([[True, True], [False, True], [True, True]])  #: A's market shut as B is bought
    ones = np.full((3, 2), 1_000_000, dtype=np.int64)
    whole = ones // 1_000_000
    for price in (10_000, 100, 7):  #: at a fine price no rounding is left to pay the costs
        book = judge_book.run(
            flat // 10_000 * price, rotate, CAPITAL, judge_book.Costs(), ones, shut, whole
        )
        assert book.equity[2] > 0.99 * CAPITAL and book.equity[1] < book.equity[0], price
    free = judge_book.Costs(0, 0, 0)  #: a split is no trade: only a charge on its shares would show
    assert judge_book.run(halved, held, CAPITAL, free, rates, sat, split).equity == (CAPITAL,) * 3
    rates[1, 1] = 0
    with pytest.raises(ValueError, match=r"day 1 has no pound rate for lines \[1\]"):
        _book(flat, held, Hard(rates, sat, np.ones((3, 2), dtype=np.int64)))
