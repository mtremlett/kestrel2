"""Combinations of three to five families, each part earning its place on later years (RB-830)."""

from __future__ import annotations

import numpy as np
import pytest

from lab import grid_combo
from lab.grid_combo import Part


def test_a_combination_keeps_only_the_parts_that_earn_on_later_years_one_a_family() -> None:
    """Two earning parts are kept; one earning only early and one never earning are dropped on
    the later days, though all days would keep the early one; bad shapes are refused by name."""
    rng = np.random.default_rng(1)
    days, cut = 2000, 1000
    a, b, c, d = (rng.random(days) < 0.6 for _ in range(4))
    early = np.arange(days) < cut
    gains = rng.normal(0.0, 0.01, days) + 0.006 * a + 0.006 * b + 0.006 * (c & early)
    parts = (
        Part("trend", "ema_cross", a),
        Part("bands", "bollinger_squeeze", b),
        Part("early", "rsi_mean_revert", c),
        Part("idle", "williams_r", d),
    )
    assert grid_combo.earned(parts, gains, cut) == ("trend", "bands")
    assert grid_combo.earned(parts, gains, 0) == ("trend", "bands", "early")
    twin = (*parts[:3], Part("twin", "ema_cross", d))
    with pytest.raises(ValueError, match="ema_cross"):
        grid_combo.earned(twin, gains, cut)
    with pytest.raises(ValueError, match="2"):
        grid_combo.earned(parts[:2], gains, cut)
    six = (*parts, Part("e", "macd_zero_cross", a), Part("f", "cci_trend", b))
    with pytest.raises(ValueError, match="6"):
        grid_combo.earned(six, gains, cut)


def test_every_combination_whose_parts_all_earn_is_kept_and_a_planted_useless_part_never() -> None:
    """Of three earning parts and one useless one, only the set of the three is kept; over
    100,000 sets is refused by naming the cap before any is judged."""
    rng = np.random.default_rng(1)
    days, cut = 2000, 1000
    a, b, c, d = (rng.random(days) < 0.6 for _ in range(4))
    gains = rng.normal(0.0, 0.01, days) + 0.006 * a + 0.006 * b + 0.006 * c
    parts = (
        Part("trend", "ema_cross", a),
        Part("bands", "bollinger_squeeze", b),
        Part("revert", "rsi_mean_revert", c),
        Part("useless", "williams_r", d),
    )
    assert grid_combo.kept(parts, gains, cut) == (("trend", "bands", "revert"),)
    many = tuple(Part(f"p{i}", f"family{i}", a) for i in range(30))
    with pytest.raises(ValueError, match=r"100,?000"):
        grid_combo.kept(many, gains, cut)


def test_combinations_are_listed_one_a_family_under_the_phase_budget_with_the_whole_count_told() -> (  # noqa: E501 - the card names this test
    None
):
    """Four families of 2, 2, 2 and 1 settings make 20 threes and 8 fours: 28 in all."""
    settings = {"ema_cross": 2, "bollinger_squeeze": 2, "rsi_mean_revert": 2, "williams_r": 1}
    listed = grid_combo.variants(settings, cap=10)
    assert listed.total == 28
    assert len(listed.chosen) == 10
    for variant in listed.chosen:
        families = [family for family, _ in variant]
        assert 3 <= len(families) <= 5
        assert len(set(families)) == len(families)
        assert all(0 <= at < settings[family] for family, at in variant)
    assert len(set(listed.chosen)) == 10
    assert grid_combo.variants(settings, cap=10) == listed
    assert len(grid_combo.variants(settings, cap=100).chosen) == 28
    assert grid_combo.PHASE_CAP == 100_000
    with pytest.raises(ValueError, match="cap"):
        grid_combo.variants(settings, cap=0)
