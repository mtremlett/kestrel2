"""His combination search run in one call over the families' settings (RB-830)."""

from __future__ import annotations

import numpy as np
import pytest

from lab import grid_combo_search


def test_one_call_searches_the_listed_combinations_and_keeps_only_those_whose_every_part_earns() -> (  # noqa: E501 - the card names this test
    None
):
    """Three families earn at their first setting only, a fourth never: of 28 combinations
    tried, only the three first settings together are kept; a cap of five tries five of 28; a
    family a day short is refused by name."""
    rng = np.random.default_rng(1)
    days, cut = 2000, 1000
    names = ("ema_cross", "bollinger_squeeze", "rsi_mean_revert")
    good = {f: rng.random(days) < 0.6 for f in names}
    gains = rng.normal(0.0, 0.01, days) + sum(0.006 * g for g in good.values())
    blocks = {f: np.stack([g, rng.random(days) < 0.6]) for f, g in good.items()}
    blocks["williams_r"] = np.stack([rng.random(days) < 0.6])
    found = grid_combo_search.run(blocks, gains, cut)
    best = (("bollinger_squeeze", 0), ("ema_cross", 0), ("rsi_mean_revert", 0))
    assert found.kept == (best,)
    assert (found.tried, found.total) == (28, 28)
    capped = grid_combo_search.run(blocks, gains, cut, cap=5)
    assert capped.kept == (best,)
    assert (capped.tried, capped.total) == (5, 28)
    short = {**blocks, "williams_r": blocks["williams_r"][:, 1:]}
    with pytest.raises(ValueError, match="williams_r"):
        grid_combo_search.run(short, gains, cut)
