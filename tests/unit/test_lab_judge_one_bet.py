from __future__ import annotations

import numpy as np

from lab import judge_one_bet
from lab import judge_strategies as js


def test_strategies_that_are_one_bet_are_grouped_and_each_names_the_one_it_moves_most_with() -> (
    None
):
    """RB-790: candidates that are one bet are named together, each with its nearest."""
    rng = np.random.default_rng(7)
    a = rng.normal(0.0, 0.01, 500)
    twin = a + rng.normal(0.0, 0.002, 500)
    other = rng.normal(0.0, 0.01, 500)
    gains = {"a": a, "twin": twin, "other": other}
    groups = judge_one_bet.groups(gains)
    assert sorted(sorted(group) for group in groups) == [["a", "twin"], ["other"]]
    assert len(groups) == js.bets(gains)
    near = judge_one_bet.nearest(gains)
    assert near["a"][0] == "twin" and near["a"][1] > 0.9
    assert near["twin"][0] == "a" and near["twin"][1] > 0.9
    assert near["other"][0] in {"a", "twin"} and near["other"][1] < 0.35
