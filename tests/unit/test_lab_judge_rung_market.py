"""Root-blocker row 417: the market rung asks a strategy's book against its lines at equal risk."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray

from lab import judge_strategies
from lab.judge_holdings import Holdings
from lab.judge_rung_market import MARKET_MARKS, holdings
from lab.worlds import YEAR

DAYS = 2500


def _funds(*rises: float) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    """Funds that move apart, each with its own daily rise, then a cash fund that earns nothing:
    their moves, read back from whole prices, and those prices."""
    rng = np.random.default_rng(506)
    moves = np.stack([*(rng.normal(r, 0.01, DAYS) for r in rises), np.zeros(DAYS)], axis=1)
    closes = np.round(1_000_000 * np.cumprod(1 + moves, axis=0)).astype(np.int64)
    return closes[1:] / closes[:-1] - 1, closes


def _board_says(asked: NDArray[np.int64], closes: NDArray[np.int64]) -> bool:
    """The whole market rung on a rule that asks these holdings, by the board's own path."""
    days = tuple(date(2000, 1, 3) + timedelta(n) for n in range(len(closes)))
    judge_strategies.register("held", closes, asked, warm=1)
    said = holdings(Holdings("held", closes, days), dict(MARKET_MARKS))
    judge_strategies.REGISTERED.clear()
    return said


def test_a_day_in_a_second_fund_or_a_fixed_mix_leaves_a_holder_no_better_than_its_funds() -> None:
    """Shares that rise a little and gold that rises twice as fast, on forty markets. Gold held all
    along, the same with one day's hundredth in the shares, and a fixed fifth in the shares are each
    refused on every one: before, the token day let gold through. A rule that knows which of the two
    does better next month, and holds that one, stands on every one."""
    let = {"gold": 0, "a token day": 0, "a fixed mix": 0, "knows": 0}
    for seed in range(40):
        rng = np.random.default_rng(10_000 + seed)
        moves = np.column_stack(
            [rng.normal(0.0003, 0.01, DAYS), rng.normal(0.0006, 0.01, DAYS), np.full(DAYS, 4e-5)]
        )
        closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
        asked = {name: np.zeros(closes.shape, dtype=np.int64) for name in let}
        asked["gold"][:, 1] = asked["a token day"][:, 1] = 9_000
        asked["a token day"][1_000, 0] = 100
        asked["a fixed mix"][:] = (1_800, 7_200, 0)
        month = closes[::21, :2]
        gains = np.vstack([month[1:] / month[:-1], [[1.0, 1.0]]])
        best = np.repeat(gains.argmax(axis=1), 21)[:DAYS]
        asked["knows"][np.arange(DAYS), best] = 9_000
        for name, holds in asked.items():
            let[name] += _board_says(holds, closes)
    assert let == {"gold": 0, "a token day": 0, "a fixed mix": 0, "knows": 40}


def test_one_joint_take_off_refuses_any_fixed_mix_and_passes_a_timer_with_a_gain_of_its_own() -> (
    None
):
    """His 23 Dec (O742): the one proof. What is left after SPY and every fund held, taken off
    together, must stand at the batch mark: a holder of a mix of them has nothing left."""
    rng = np.random.default_rng(5)
    n = 20 * YEAR
    up = (np.arange(n) // 60) % 2 == 0
    spy = rng.normal(0.0004, 0.01, n) + np.where(up, 0.0008, -0.0008)
    other = rng.normal(0.0003, 0.008, n)
    cash = np.zeros(n)
    closes = np.rint(1_000_000 * np.exp(np.cumsum(np.column_stack([spy, other, cash]), axis=0)))
    closes = closes.astype(np.int64)
    days = tuple(date(2000, 1, 3) + timedelta(i) for i in range(n))
    mix = np.zeros(closes.shape, dtype=np.int64)
    mix[:, 0], mix[:, 1] = 3000, 6000
    timer = np.zeros(closes.shape, dtype=np.int64)
    timer[up, 0] = 9000
    marks = dict(MARKET_MARKS)
    for name, weights, passes in (("a mix", mix, False), ("a timer", timer, True)):
        judge_strategies.register(name, closes, weights, warm=1)
        assert holdings(Holdings(name, closes, days), marks) is passes, name
    judge_strategies.REGISTERED.clear()
