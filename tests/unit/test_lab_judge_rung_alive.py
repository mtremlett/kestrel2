"""The alive rung: a market holding a line that stopped for good is refused, by it alone."""

from collections.abc import Iterator

import numpy as np
import pytest

from lab import judge, judge_results, judge_rung_alive, judge_strategies
from lab.judge_holdings import Holdings
from lab.worlds import YEAR, Plant


def test_a_market_with_a_line_that_stopped_for_good_is_refused_by_the_alive_rung_alone() -> None:
    """The alive rung refuses a dead line on five seeds of five, passes the rest, answers held."""
    named = {r.name: r for r in judge.WRITTEN}
    assert "alive" in named, f"no alive rung is written: {sorted(named)}"
    rung = named["alive"]
    marks = dict(rung.marks)
    for seed in range(5):
        assert not rung.judge(judge.market(seed, Plant(None, fault="died")), marks), seed
        for plant in (Plant(1.0), Plant(None), Plant(None, fault="fall")):
            assert rung.judge(judge.market(seed, plant), marks), (seed, plant)
    assert judge.OWNER["died"] == "alive"
    assert judge.faults(rung, judge.DOOR_COLUMNS["alive"]) == []


@pytest.fixture(autouse=True)
def _forgets() -> Iterator[None]:
    """No made-up rule outlives its test."""
    yield
    judge_strategies.REGISTERED.clear()


def _asked(still: slice, held: slice) -> tuple[bool, float]:
    """The rung's answer and the figure kept beside it, for a rule that holds fund 1 through `held`
    alone while its price stands through `still`; fund 0 and cash move every day."""
    rng = np.random.default_rng(1060)
    closes = np.rint(10_000 * np.exp(np.cumsum(rng.normal(0, 0.01, (3000, 3)), axis=0)))
    closes[still, 1] = closes[still.start, 1]
    grid = closes.astype(np.int64)
    asked = np.zeros(grid.shape, dtype=np.int64)
    asked[held.start - 1 : held.stop - 1, 1] = 9_000  #: held from the day after
    judge_strategies.register("ruled", grid, asked)
    h, marks = Holdings("ruled", grid, ()), dict(judge_rung_alive.ALIVE.marks)
    return judge_rung_alive.holdings(h, marks), judge_results.RUNG_FIGURES["alive"](h, marks)[
        0
    ] or 0


def test_a_fund_that_stands_still_for_a_year_while_it_is_held_is_refused_whenever_that_was() -> (
    None
):
    """RB-1060: a fund frozen 2,000 sessions in mid-history that trades again before the end is
    refused when held then, all along or for a part of it; frozen for exactly a year it is refused,
    for a session less it is not. Held only before the frozen spell and after it, it is no fault of
    the rule's; a fund dead to the last day is refused though never held, as ever."""
    assert _asked(slice(500, 2501), slice(100, 3000)) == (False, 1)
    assert _asked(slice(500, 2501), slice(1000, 1300)) == (False, 1)
    assert _asked(slice(500, 501 + YEAR), slice(100, 3000)) == (False, 1)
    assert _asked(slice(500, 500 + YEAR), slice(100, 3000)) == (True, 0)
    assert _asked(slice(500, 2501), slice(100, 400)) == (True, 0)
    assert _asked(slice(500, 2501), slice(2600, 2900)) == (True, 0)
    assert _asked(slice(2700, 3000), slice(100, 400)) == (False, 1)
