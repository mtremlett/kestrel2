"""The gain with every cost doubled (docs/PLAN.md, PLUMB 4-i), against a plain calculation."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_costs, worlds

CAPITAL = 1_000_000_000  #: pence, ten million pounds: the percentage commission beats its floor
SCHEDULE = judge_book.Costs(commission_bp=5, minimum=100, half_spread_bp=10)


def _plain_gain(closes: NDArray[np.int64], held: NDArray[np.int64], times: int) -> int:
    """The account's mean daily gain worked by hand, each of the three costs `times` its schedule:
    shares as dictionaries, money in whole pence, pounds, markets always open; a line whose ask
    stands is left alone inside 5 points of the account, or a quarter of its ask."""
    shares = [0] * closes.shape[1]
    asked = [0.0] * closes.shape[1]
    cash = CAPITAL
    for day, price in enumerate(closes):
        worth = cash + sum(n * int(p) for n, p in zip(shares, price, strict=True))
        for i, p in enumerate(price):
            ask = int(held[day][i]) / 10_000
            near = abs(shares[i] * int(p) / worth - ask) <= min(0.05, ask / 4)
            want = shares[i] if ask == asked[i] and near else int(worth * ask / int(p))
            asked[i] = ask
            size = abs(Decimal((want - shares[i]) * int(p)))
            if size:
                fee = (size * SCHEDULE.commission_bp * times / 10_000).quantize(1, ROUND_HALF_UP)
                spread = (size * SCHEDULE.half_spread_bp * times / 10_000).quantize(
                    1, ROUND_HALF_UP
                )
                cash -= (want - shares[i]) * int(p) + int(max(Decimal(100 * times), fee) + spread)
            shares[i] = want
    final = cash + sum(n * int(p) for n, p in zip(shares, closes[-1], strict=True))
    return (final - CAPITAL) // len(closes)


def test_the_gain_read_with_every_cost_doubled_equals_the_separate_calculation_to_the_penny() -> (
    None
):
    """20 planted books: the gain at single and at double costs is the plain calculation's, to the
    penny (each cost doubled alone is a different gain); a rising line held steadily has a gain,
    and the times costs may rise before it is gone is where the plain calculation finds it."""
    for seed in range(20):
        world = worlds.make(seed, worlds.Plant(edge=0.5 if seed % 2 else None))
        closes = np.maximum(
            1, np.round(10_000 * np.exp(np.cumsum(world.returns.T, axis=0)))
        ).astype(np.int64)
        held = (np.random.default_rng(seed).integers(0, 2, closes.shape) * 900).astype(np.int64)
        got = judge_costs.read(closes, held, CAPITAL, SCHEDULE)
        days = len(closes)
        assert abs(got.gain - _plain_gain(closes, held, 1)) < 1 and got.gain != got.doubled, seed
        assert abs(got.doubled - _plain_gain(closes, held, 2)) < 1, seed
        for part in (
            judge_book.Costs(10, 100, 10),
            judge_book.Costs(5, 200, 10),
            judge_book.Costs(5, 100, 20),
        ):
            assert judge_costs.read(closes, held, CAPITAL, part).doubled != got.doubled, seed
        assert got.times == 0.0, days
    rising = (10_000 * 1.00021 ** np.arange(200)).astype(np.int64).reshape(200, 1)
    steady = np.full((200, 1), 900, dtype=np.int64)
    book = judge_costs.read(rising, steady, CAPITAL, SCHEDULE)
    near = [_plain_gain(rising, steady, int(book.times) + f) for f in (0, 1)]
    assert 1 < book.times < float("inf") and near[0] > 0 > near[1]
    free = judge_costs.read(rising, steady, CAPITAL, judge_book.Costs(0, 0, 0))
    assert free.gain > 0 and free.gain == free.doubled and free.times == float("inf")
