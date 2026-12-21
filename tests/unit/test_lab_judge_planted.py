"""The planted strategy's yearly Sharpe is the one left after the desk's costs (PLUMB 10b-a)."""

import numpy as np
import pytest

from lab import judge, judge_book, judge_market, judge_rung_market
from lab.judge_planted import PLANTED_CAPITAL, planted_market
from lab.worlds import YEAR


def _sharpe(seed: int, planted: float) -> float:
    returns = planted_market(seed, planted).book.returns
    return float(returns.mean() / returns.std() * np.sqrt(YEAR))


@pytest.mark.parametrize("planted", [1.0, 0.7, 0.4, 0.0])
def test_the_planted_yearly_sharpe_is_the_one_left_after_the_desks_costs(planted: float) -> None:
    mean = np.mean([_sharpe(seed, planted) for seed in range(200)])
    assert abs(mean - planted) < 0.03, f"planted {planted} read {mean:.3f} after costs"


def test_a_planted_market_is_twenty_five_years_as_the_frozen_rates_were_measured_on() -> None:
    one = planted_market(3, 1.0)
    assert one.closes.shape == (25 * YEAR, 1)
    assert len(one.book.returns) >= 25 * YEAR - 1  # the book is paid on every session
    assert abs(np.mean([_sharpe(s, 0.7) for s in range(60)]) - 0.7) < 0.1


def test_a_planted_market_of_five_years_is_five_years_and_the_default_is_the_twenty_five_year_one() -> (  # noqa: E501 - the box names this test
    None
):
    assert planted_market(3, 1.0, years=5).closes.shape == (5 * YEAR, 1)
    assert np.array_equal(planted_market(3, 1.0, years=25).closes, planted_market(3, 1.0).closes)


def test_one_seed_gives_one_market_whose_book_is_the_desks_own_and_pays_its_costs() -> None:
    one, again = planted_market(7, 1.0), planted_market(7, 1.0)
    assert (one.closes == again.closes).all() and one.book.equity == again.book.equity
    assert one.closes.shape == (25 * YEAR, 1)
    assert 8 <= np.count_nonzero(np.diff(one.weights[:, 0])) / 25 * 2 <= 14  # about 6 trades a year
    desk = judge_book.run(one.closes, one.weights, PLANTED_CAPITAL, judge_book.Costs())
    assert one.book.equity == desk.equity
    free = judge_book.run(one.closes, one.weights, PLANTED_CAPITAL, judge_book.Costs(0, 0, 0))
    assert free.equity[-1] > one.book.equity[-1]


def test_a_planted_edge_left_after_its_line_is_the_planted_sharpe_and_a_ride_is_still_refused() -> (
    None
):
    left, book = [], []
    for seed in range(100):
        m = planted_market(seed, 1.0)
        c = m.closes[:, 0].astype(np.float64)
        r = np.concatenate(([0.0], c[1:] / c[:-1] - 1.0))
        got = judge_market.read(m.book, r, [judge_market.Line(r, 0, len(r) - 1)])
        assert isinstance(got, judge_market.Read)
        rest = (m.book.returns - got.link * r).std()
        left.append(got.after_market / rest * np.sqrt(YEAR))
        book.append(m.book.returns.mean() / m.book.returns.std() * np.sqrt(YEAR))
    assert abs(np.mean(left) - 1.0) < 0.1, f"left after the line {np.mean(left):.2f}, not 1.0"
    assert abs(np.mean(book) - 1.0) < 0.1, f"book {np.mean(book):.2f}, not 1.0"
    assert (
        sum(judge.right(judge_rung_market.STRATEGY_RUNG, "strategy-rides", s) for s in range(30))
        >= 28
    )
    assert all(
        judge.right(judge_rung_market.STRATEGY_RUNG, "strategy-double", s) for s in range(30)
    )
