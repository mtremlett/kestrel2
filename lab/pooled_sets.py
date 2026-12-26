"""The settings each family's pooled search tries, fixed before any run (RB-858).

A family's set is worked out from its own ranges alone: a few values of each range (both ends
and those between), crossed, the order rule kept, at most `MOST` spread evenly. No price, store,
result or score is read, so the set cannot be chosen by how it did, and it is the same each call.
"""

from __future__ import annotations

from decimal import Decimal
from itertools import product

from lab.presets import Preset, spread
from lab.spec import Spec

(MOST,) = (Preset.THOROUGH.value,)  #: the most settings a family may hold, as a pass's thorough
SEED = 0  #: the fixed draw of each range's inner values


def chosen(spec: Spec) -> tuple[tuple[int | Decimal, ...], ...]:
    """The family's pooled settings: its ranges' values, crossed, kept by its order rule, the
    fewest values of each range that leave every range more than one value (all if none do)."""
    held: list[tuple[int | Decimal, ...]] = []
    for count in (3, 6, 10):  # the fewest values of a range that leave each more than one
        kept = [spread(v, count, SEED + i) for i, v in enumerate(spec.ranges.values())]
        held = [values for values in product(*kept) if spec.ordered(values)]
        if all(len({h[i] for h in held}) >= min(2, len(r)) for i, r in enumerate(kept)):
            break
    if len(held) > MOST:
        held = [held[i * (len(held) - 1) // (MOST - 1)] for i in range(MOST)]
    return tuple(held)
