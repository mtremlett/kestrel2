"""The walk-forward rung's mark is set by the years it is shown, never by a result."""

from __future__ import annotations

import numpy as np
import pytest

from lab import judge_rung_walk
from lab.worlds import SETTINGS, SWING, YEAR, SettingsMarket

YEARS, WORLDS = 25, 200


def market(seed: int, edge: float) -> SettingsMarket:
    """Ten settings over 25 years; settings 3 to 5 each pay a yearly Sharpe of `edge`."""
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
    """Over 25 years (15 not chosen on) a true 1.0 passes in 165 of 200 or more and no edge in 2 of
    200 at most (the luck rung's own false passes); the mark moves with the years."""
    true = sum(judge_rung_walk.fitted(market(s, 1.0), marks) for s in range(WORLDS))
    none = sum(judge_rung_walk.fitted(market(s, 0.0), marks) for s in range(WORLDS))
    assert true >= 165 and none <= 2, (true, none)
    assert judge_rung_walk.mark_for(3.16, 10, judge_rung_walk.SET) == 3.16
    assert judge_rung_walk.mark_for(3.16, 15, judge_rung_walk.SET) < 3.16
    assert (
        judge_rung_walk.mark_for(3.16, 15, judge_rung_walk.SET)
        > judge_rung_walk.mark_for(3.16, 40, judge_rung_walk.SET)
        or judge_rung_walk.mark_for(3.16, 40, judge_rung_walk.SET) >= 2.5
    )
