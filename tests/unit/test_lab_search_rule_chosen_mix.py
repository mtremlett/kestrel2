"""F9 of the frozen strategy list, on made-up markets worked out by hand."""

from __future__ import annotations

from datetime import date
from itertools import product

import numpy as np

from desk import venues
from lab.judge_strategies import KINDS, Grid
from lab.search_rule_chosen_mix import best, decide, mixes
from lab.search_sums import FUND, Shares

DAYS = venues.sessions("US", date(2004, 1, 2), date(2006, 1, 17))  #: stops mid-month


def _market(moves: Shares) -> Grid:
    """Closes, whole pence, from each fund's daily gains."""
    return np.asarray(np.round(1e8 * np.cumprod(1 + moves, axis=0)), dtype=np.int64)


def _still() -> Shares:
    """Ten funds that never move."""
    return np.zeros((len(DAYS), KINDS))


def _at(year: int, month: int, day: int) -> int:
    """A date's row."""
    return DAYS.index(date(year, month, day))


THREE = [FUND["VTI"], FUND["IEF"], FUND["GLD"]]
BASE = (0.5, 0.3, 0.2)
CALM = np.zeros((3, 3))
NONE = np.zeros(3, dtype=np.int64)


def test_only_gold_rising_takes_it_to_70_per_cent_and_never_more() -> None:
    """70% gold is 0.5 over its 20%, so the others are 0.5 under theirs, 1.0 in all: the limit.
    Nothing before a year of changes; the seven other funds, rising faster, are never bought."""
    moves = _still() + 0.002
    moves[:, [*THREE, FUND["SHY"]]] = 0, 0, 0.001, 0
    held, first = decide(_market(moves), DAYS), _at(2005, 1, 31)
    assert not held[:first].any() and np.allclose(held[first:, FUND["GLD"]], 0.7)
    assert not np.delete(held, THREE, axis=1).any()


def test_nothing_beating_cash_by_its_cost_is_all_idle() -> None:
    """All three fall; and all three up 0.05% a month over cash, under the 0.10% a trade costs,
    are not bought anew, yet are kept once held."""
    moves = _still()
    moves[:, THREE] = -0.0005
    assert not decide(_market(moves), DAYS).any()
    gain = np.array([0.0005, 0.0005, 0.0005])
    assert best(mixes(), gain, 0.0, CALM, NONE).tolist() == [0, 0, 0]
    kept = np.array([50, 30, 20])
    assert best(mixes(), gain, 0.0, CALM, kept).tolist() == kept.tolist()


def test_a_tie_goes_to_the_smaller_trade_then_to_the_fund_listed_first() -> None:
    """All alike: of every full mix, as near as may be to the one held; from nothing, all US
    shares, which are 0.5 over their half and the others 0.5 under, just inside the limit."""
    alike = np.array([0.01, 0.01, 0.01])
    assert best(mixes(), alike, 0.0, CALM, np.array([40, 40, 20])).tolist() == [40, 40, 20]
    assert best(mixes(), alike, 0.0, CALM, NONE).tolist() == [100, 0, 0]
    paid_away = np.array([0.001, 0.001, 0.001])  #: every purchase earns just what it costs
    assert best(mixes(), paid_away, 0.0, CALM, NONE).tolist() == [0, 0, 0]


def _worth(mix: tuple[int, ...], gain: Shares, cash: float, cov: Shares, now: Grid) -> float | None:
    """One mix's gain after cost, added up a fund at a time, or None outside a limit."""
    shares = [m / 100 for m in mix]
    total = sum(shares)
    if total > 1 + 1e-9:
        return None
    if total and sum(abs(s / total - b) for s, b in zip(shares, BASE, strict=True)) > 1 + 1e-9:
        return None
    risk = sum(shares[i] * shares[j] * float(cov[i, j]) for i in range(3) for j in range(3))
    if risk**0.5 > 0.07 + 1e-9:
        return None
    traded = sum(abs(s - n / 100) for s, n in zip(shares, now, strict=True))
    earned = sum(s * float(g) for s, g in zip(shares, gain, strict=True))
    return float(earned + (1 - total) * cash - 0.001 * traded)


def _month(rng: np.random.Generator) -> tuple[Shares, float, Shares]:
    """A random month: the expected gains, cash's, and a yearly covariance of 3% to 40% swings."""
    past = rng.normal(0, rng.uniform(0.002, 0.025, 3), (11, 3))
    return rng.normal(0.004, 0.01, 3), float(rng.uniform(0, 0.004)), np.cov(past.T) * 252


def test_a_thousand_random_months_break_no_limit_and_no_coarse_mix_beats_the_choice() -> None:
    """Each month from the last one's choice, every 10% step tried by the slow separate sum."""
    rng, every, now = np.random.default_rng(41), mixes(), NONE
    coarse = [m for m in product(range(0, 101, 10), repeat=3) if sum(m) <= 100]
    idle = 0
    for _ in range(1000):
        gain, cash, cov = _month(rng)
        chosen = best(every, gain, cash, cov, now)
        mine = _worth(tuple(chosen.tolist()), gain, cash, cov, now)
        assert mine is not None, chosen
        others = [_worth(m, gain, cash, cov, now) for m in coarse]
        assert mine >= max(w for w in others if w is not None) - 1e-9
        idle, now = idle + (not chosen.any()), chosen
    assert 0 < idle < 1000


def test_the_choice_is_the_slow_separate_checks_own_to_1_per_cent() -> None:
    """Three random months, every 1% step added up a fund at a time."""
    rng, now = np.random.default_rng(42), np.array([20, 20, 10])
    for _ in range(3):
        gain, cash, cov = _month(rng)
        worths = {
            m: w
            for a, b in product(range(101), repeat=2)
            for c in range(101 - min(a + b, 101))
            if (w := _worth(m := (a, b, c), gain, cash, cov, now)) is not None
        }
        slow = max(worths, key=lambda m: worths[m])
        assert np.abs(best(mixes(), gain, cash, cov, now) - slow).max() <= 1, slow


def test_later_days_change_no_earlier_answer() -> None:
    """On wandering funds, stopped mid-month, on a month's end and the day after."""
    steps = np.random.default_rng(9).normal(0.0004, 0.008, (len(DAYS), KINDS))
    closes = _market(steps)
    whole = decide(closes, DAYS)
    assert whole.any() and (whole.sum(axis=1) <= 1 + 1e-9).all()
    end = _at(2005, 11, 30)
    for stop in (end - 7, end + 1, end + 2):
        assert np.array_equal(decide(closes[:stop], DAYS[:stop]), whole[:stop])
