"""grid_combo_search - HIS COMBINATION SEARCH IN ONE CALL over the families' settings.

Each family hands its in-or-out answer for every day at each of its settings, one row a
setting. The combinations are listed by `grid_combo.variants` under the phase budget, each is
judged by `grid_combo.earned` on the days from the cut on, and only those whose every part
earns are kept, with how many were tried and how many there were in all."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from lab import grid_combo
from lab.grid_combo import PHASE_CAP, Part, Variant


@dataclass(frozen=True)
class Search:
    """The combinations kept, how many were tried, and how many there were without the cap."""

    kept: tuple[Variant, ...]
    tried: int
    total: int


def run(
    blocks: Mapping[str, NDArray[np.bool_]],
    gains: NDArray[np.float64],
    cut: int,
    cap: int = PHASE_CAP,
) -> Search:
    """Every combination of 3-5 families, one setting each, up to `cap`, kept only where its
    every part earns from `cut` on. A family whose answers are not one row a setting of one
    answer a day of `gains` is refused by name before any is judged."""
    days = len(gains)
    for family, block in blocks.items():
        if block.ndim != 2 or block.shape[1] != days:
            raise ValueError(f"{family}: answers of shape {block.shape}, not (settings, {days})")
    listing = grid_combo.variants({f: len(b) for f, b in blocks.items()}, cap)
    kept = tuple(
        variant
        for variant in listing.chosen
        if len(grid_combo.earned(_parts(variant, blocks), gains, cut)) == len(variant)
    )
    return Search(kept, len(listing.chosen), listing.total)


def _parts(variant: Variant, blocks: Mapping[str, NDArray[np.bool_]]) -> tuple[Part, ...]:
    """The variant's parts, each named for its family and setting."""
    return tuple(Part(f"{f}[{at}]", f, blocks[f][at]) for f, at in variant)
