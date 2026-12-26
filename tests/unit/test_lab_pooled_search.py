"""The pooled search: a few settings fixed beforehand, each scored over every held line at once."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab import pooled_search

DAYS = 1500
SPREAD = 0.01


def _family(
    rng: np.random.Generator, lines: int, days: int, edge: float
) -> dict[str, NDArray[np.float64]]:
    """Twenty settings' later-year daily gains on `lines` lines. Nineteen are plain noise; the
    planted one is noise set to mean nothing and spread `SPREAD` on every line, plus `edge`, so on
    its own each line's mean stands exactly edge / SPREAD * sqrt(days) errors above nothing."""
    books = {f"s{i:02d}": rng.normal(0.0, SPREAD, (lines, days)) for i in range(19)}
    noise = rng.normal(0.0, 1.0, (lines, days))
    noise = (noise - noise.mean(axis=1, keepdims=True)) / noise.std(axis=1, keepdims=True)
    books["planted"] = noise * SPREAD + edge
    return books


def test_a_weak_edge_shared_by_many_lines_is_found_pooled_and_no_edge_gives_no_more_finds_than_luck_allows(  # noqa: E501 - the box's named check
) -> None:
    rng = np.random.default_rng(858)
    books = _family(rng, 40, DAYS, SPREAD / np.sqrt(DAYS))
    got = pooled_search.search(books)
    assert got.tries == 20
    assert "planted" in got.finds
    alone = [pooled_search.search({k: v[i : i + 1] for k, v in books.items()}) for i in range(40)]
    assert all("planted" not in a.finds for a in alone)
    null = np.random.default_rng(1858)
    found = sum(bool(pooled_search.search(_family(null, 20, 500, 0.0)).finds) for _ in range(100))
    assert found <= 5
