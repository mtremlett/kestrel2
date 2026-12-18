"""The walk-forward rung lets a true edge through at the frozen rate at the luck rung's own mark."""

from __future__ import annotations

import numpy as np
import pytest

from lab import judge_rung_luck, judge_rung_walk
from lab.worlds import SETTINGS, SWING, YEAR, SettingsMarket

YEARS, WORLDS = 25, 200


def market(seed: int, edge: float) -> SettingsMarket:
    """Ten settings over 25 years; settings 4 to 6 each pay a yearly Sharpe of `edge`."""
    mean = np.zeros((SETTINGS, YEARS * YEAR))
    mean[3:6] = edge
    noise = np.random.default_rng(seed).standard_normal(mean.shape)
    return SettingsMarket(SWING * (noise + mean / np.sqrt(YEAR)), (), (), None)


@pytest.fixture
def marks() -> dict[str, float]:
    """The walk rung's frozen mark."""
    return dict(judge_rung_walk.WALK_MARKS)


def test_the_walk_mark_lets_a_true_edge_through_at_the_frozen_rate_and_no_edge_no_more_than_luck(
    marks: dict[str, float],
) -> None:
    """Over 25 years (20 not chosen on) a true 1.0 passes in 83 of 100 or more and no edge in 2 of
    200 at most (the luck rung's own false passes), at the luck rung's own mark, never lowered:
    the walk is shown every year after the fifth, so a true edge's figure grows with them."""
    assert marks["mark"] == 3.16 and judge_rung_walk.OWN_YEARS == 5
    true = sum(judge_rung_walk.fitted(market(s, 1.0), marks) for s in range(WORLDS // 2))
    none = sum(judge_rung_walk.fitted(market(s, 0.0), marks) for s in range(WORLDS))
    assert true >= 83 and none <= 2, (true, none)


def test_the_walk_is_judged_at_the_mark_its_own_years_earn(marks: dict[str, float]) -> None:
    """A 20-year joined walk is read at 2.83, not luck's 25-year 3.16: seed 66's figure (2.98)
    passes, a figure of 2.7 is under the mark (no edge: the frozen-rate test above)."""
    assert judge_rung_luck.years_mark(20) == pytest.approx(2.83, abs=0.005)
    assert judge_rung_walk.fitted(market(66, 1.0), marks)
    assert 2.7 < judge_rung_luck.years_mark(20) < 2.98
