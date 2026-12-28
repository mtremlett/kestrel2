"""search_waves - THE SEARCH IN WAVES, AN INDICATOR AT A TIME, PRICE AGAINST THE EMA FIRST (RB-1114)
A wave is one family of `search_waves.toml`: every line gets its whole neighbourhood of settings.
Here, the waves in their order and each one's settings; the walk over the lines comes next."""

from __future__ import annotations

import itertools
import tomllib
from pathlib import Path

WAVES = tomllib.loads(Path(__file__).with_suffix(".toml").read_text("utf-8"))  # bounded: one table
GRIDS = {f: tuple(map(tuple, wave["values"])) for f, wave in WAVES.items()}


def settings(family: str) -> list[tuple[int, ...]]:
    """Every setting of a family's neighbourhood that is a rule at all, in its grid's order."""
    keep, whole = WAVES[family].get("keep"), itertools.product(*GRIDS[family])
    if keep == "rising":
        return [s for s in whole if list(s) == sorted(set(s))]
    return [s for s in whole if not keep or (s[0] > s[1]) == (keep == "falling")]
