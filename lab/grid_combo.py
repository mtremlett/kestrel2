"""grid_combo - THREE TO FIVE FAMILIES JOINED AS ONE STRATEGY, each part earning on later years.

A part is a family's in-or-out answer for every day. The combination is in the market only on
days every part is in. Each part is dropped in turn and judged by the ladder's own drop-one test
(`lab.ablation`) on the days from the cut on, never the days used to choose it; a part whose loss
leaves the edge inside its error is dropped. Costs are in the gains handed in."""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from lab import ablation

FEWEST_PARTS = 3  #: parts a combination needs
MOST_PARTS = 5  #: parts a combination may hold
PHASE_CAP = 100_000  #: combinations a phase may try (his budget)

Variant = tuple[tuple[str, int], ...]  #: (family, setting index) per part, families in order


@dataclass(frozen=True)
class Part:
    """One family's in-or-out answer for every day, under the part's own name."""

    name: str
    family: str
    held: NDArray[np.bool_]


def earned(parts: tuple[Part, ...], gains: NDArray[np.float64], cut: int) -> tuple[str, ...]:
    """The names of the parts that earn on the days from `cut` on, in the order given."""
    if not FEWEST_PARTS <= len(parts) <= MOST_PARTS:
        raise ValueError(f"a combination holds {FEWEST_PARTS}-{MOST_PARTS} parts, not {len(parts)}")
    families = [p.family for p in parts]
    twice = sorted({f for f in families if families.count(f) > 1})
    if twice:
        raise ValueError(f"two parts of one family: {', '.join(twice)}")
    idle = ablation.idle({p.name: p.held[cut:] for p in parts}, gains[cut:])
    return tuple(p.name for p in parts if p.name not in idle)


@dataclass(frozen=True)
class Listing:
    """The combinations to try, and how many there would have been without the cap."""

    chosen: tuple[Variant, ...]
    total: int


def variants(settings: Mapping[str, int], cap: int = PHASE_CAP) -> Listing:
    """Every choice of 3-5 families, one setting each, the first `cap` in a fixed order."""
    if cap < 1:
        raise ValueError(f"cap must be at least 1, not {cap}")
    families = sorted(settings)
    sizes = [
        (c, math.prod(settings[f] for f in c))
        for n in range(FEWEST_PARTS, MOST_PARTS + 1)
        for c in itertools.combinations(families, n)
    ]
    total = sum(size for _, size in sizes)
    chosen: list[Variant] = []
    for combo, _ in sizes:
        ranges = [range(settings[f]) for f in combo]
        for at in itertools.product(*ranges):
            if len(chosen) == cap:
                return Listing(tuple(chosen), total)
            chosen.append(tuple(zip(combo, at, strict=True)))
    return Listing(tuple(chosen), total)
