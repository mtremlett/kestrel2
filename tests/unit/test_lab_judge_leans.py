from __future__ import annotations

import numpy as np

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
