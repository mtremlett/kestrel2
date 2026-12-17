"""The planted strategy's yearly Sharpe is the one left after the desk's costs (PLUMB 10b-a)."""

import numpy as np
import pytest

from lab import judge_book
from lab.judge_planted import PLANTED_CAPITAL, planted_market
from lab.worlds import SESSIONS, YEAR


def _sharpe(seed: int, planted: float) -> float:
    returns = planted_market(seed, planted).book.returns
    return float(returns.mean() / returns.std() * np.sqrt(YEAR))


@pytest.mark.parametrize("planted", [1.0, 0.7, 0.4, 0.0])
def test_the_planted_yearly_sharpe_is_the_one_left_after_the_desks_costs(planted: float) -> None:
    mean = np.mean([_sharpe(seed, planted) for seed in range(200)])
    assert abs(mean - planted) < 0.03, f"planted {planted} read {mean:.3f} after costs"


def test_one_seed_gives_one_market_whose_book_is_the_desks_own_and_pays_its_costs() -> None:
    one, again = planted_market(7, 1.0), planted_market(7, 1.0)
    assert (one.closes == again.closes).all() and one.book.equity == again.book.equity
    assert one.closes.shape == (SESSIONS, 1)
    assert 8 <= np.count_nonzero(np.diff(one.weights[:, 0])) / 20 * 2 <= 14  # about 6 trades a year
    desk = judge_book.run(one.closes, one.weights, PLANTED_CAPITAL, judge_book.Costs())
    assert one.book.equity == desk.equity
    free = judge_book.run(one.closes, one.weights, PLANTED_CAPITAL, judge_book.Costs(0, 0, 0))
    assert free.equity[-1] > one.book.equity[-1]
