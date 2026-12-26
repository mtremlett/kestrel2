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
