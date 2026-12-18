"""The ablation: a condition that adds no edge is named idle, one that does is not."""

from __future__ import annotations

import numpy as np

from lab import ablation


def test_only_the_condition_that_adds_no_edge_is_named_idle() -> None:
    rng = np.random.default_rng(7)
    n = 2000
    works = rng.random(n) < 0.5
    touches = rng.random(n) < 0.5
    returns = rng.normal(0.0, 1.0, n) + np.where(works, 0.5, 0.0)
    assert ablation.idle({"works": works, "touches": touches}, returns) == ["touches"]
