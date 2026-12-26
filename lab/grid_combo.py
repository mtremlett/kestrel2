"""grid_combo - THREE TO FIVE FAMILIES JOINED AS ONE STRATEGY, each part earning on later years.

A part is a family's in-or-out answer for every day. The combination is in the market only on
days every part is in. Each part is dropped in turn and judged by the ladder's own drop-one test
(`lab.ablation`) on the days from the cut on, never the days used to choose it; a part whose loss
leaves the edge inside its error is dropped. Costs are in the gains handed in."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from lab import ablation

FEWEST_PARTS = 3  #: parts a combination needs
MOST_PARTS = 5  #: parts a combination may hold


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
