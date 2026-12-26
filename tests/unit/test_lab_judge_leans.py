from __future__ import annotations

import numpy as np
import pytest

from lab import judge_leans


def test_a_result_carried_by_one_fund_in_one_year_falls_without_them_and_a_steady_one_holds() -> (
    None
):
    """RB-791: a result resting on one lucky fund or year is shown to rest on it."""
    rng = np.random.default_rng(5)
    years = np.repeat(np.arange(2019, 2023), 252)
    a = rng.normal(0.0, 0.01, years.size)
    b = rng.normal(0.0, 0.01, years.size)
    b[years == 2021] += 0.004
    lucky = judge_leans.leans({"A": a, "B": b}, years)
    assert lucky.best_fund == "B" and lucky.best_year == 2021
    assert lucky.whole > 1.5
    assert lucky.without_best_year < 1.0
    assert lucky.without_best_fund < 0.5
    steady = judge_leans.leans({"S": rng.normal(0.0008, 0.01, years.size)}, years)
    assert abs(steady.whole - steady.without_best_year) < 0.5


def test_a_lone_peak_shows_its_neighbours_far_below_and_a_plateau_holds_at_every_neighbour() -> (
    None
):
    """RB-791: each answer told beside its neighbouring settings, never a vote."""
    looks = (10.0, 20.0, 30.0, 40.0)
    bands = (1.0, 2.0, 3.0)
    peak = {(lk, bd): 0.1 for lk in looks for bd in bands}
    peak[(20.0, 2.0)] = 2.0
    told = judge_leans.neighbours(peak, (20.0, 2.0))
    assert set(told.figures) == {(10.0, 2.0), (30.0, 2.0), (20.0, 1.0), (20.0, 3.0)}
    assert told.worst == pytest.approx(0.1)
    plateau = {(lk, bd): 1.8 + 0.05 * (lk / 10.0) for lk in looks for bd in bands}
    assert judge_leans.neighbours(plateau, (20.0, 2.0)).worst >= 1.8
    corner = judge_leans.neighbours(plateau, (10.0, 1.0))
    assert set(corner.figures) == {(20.0, 1.0), (10.0, 2.0)}
    with pytest.raises(ValueError, match="never tried"):
        judge_leans.neighbours(plateau, (25.0, 2.0))
