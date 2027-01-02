"""A combination is kept only when it gains after its dealing costs."""

from __future__ import annotations

import numpy as np

from lab import grid_combo_search


def _kept(shortest: int, gain: float) -> int:
    """Three parts, all on together for `shortest` days in each eight such stretches: that day
    gains, any other loses as much, so every part earns before costs."""
    day = np.arange(800)
    parts = [(day // (shortest * step)) % 2 == 0 for step in (1, 2, 4)]
    together = np.logical_and.reduce(parts)
    gains = np.where(together, gain, -gain)
    blocks = {name: held[None, :] for name, held in zip("abc", parts, strict=True)}
    return len(grid_combo_search.run(blocks, gains, len(day) // 2).kept)


def test_a_combination_its_dealing_costs_would_eat_is_not_kept() -> None:
    assert _kept(50, 0.002) == 1, "a slow combination with large gains is kept"
    assert _kept(1, 0.00004) == 0, "one day's small gain never pays a buy and a sale"
