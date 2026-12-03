"""presets - HOW MUCH OF A ROW'S RANGES A PASS TRIES: quick, standard, thorough and exhaustive
give 6, 10 and 20 values of each range and every value; the ones kept are spread evenly, both
ends always in, the interior picked by a seeded draw from equal slices so the same seed gives the
same ones twice. His stop overlays (none, fixed, support trail, ATR ratchet) are crossed in.
A pass's budget is 100,000 settings: a row over it is refused by name, never cut silently
(LAD-13). The row's order rules keep only the settings they hold, as `lab.variants` does.
"""

from __future__ import annotations

import enum
import random
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import product

from lab.spec import Spec

BUDGET = 100_000  #: settings a pass may hold, the stop overlays counted


class Preset(enum.Enum):
    """How many values of each range a pass tries; None is every one."""

    QUICK = 6
    STANDARD = 10
    THOROUGH = 20
    EXHAUSTIVE = None


class Overlay(enum.Enum):
    """The stop laid over a setting."""

    NONE = "none"
    FIXED = "fixed"
    SUPPORT_TRAIL = "support_trail"
    ATR_RATCHET = "atr_ratchet"


@dataclass(frozen=True)
class Setting:
    """One setting to try: a value for each of the row's ranges, in their order, and a stop."""

    values: tuple[int | Decimal, ...]
    stop: Overlay


def spread(
    values: Sequence[int | Decimal], count: int | None, seed: int
) -> tuple[int | Decimal, ...]:
    """`count` of the values (given lowest first), the ends always in and one drawn from each
    equal slice of those between; every value when count is None or covers them all."""
    n = len(values)
    if count is None or count >= n:
        return tuple(values)
    if count < 2:
        raise ValueError(f"{count} values cannot hold both ends")
    draw = random.Random(seed)  # noqa: S311 - a repeatable draw, not a secret
    inner = range(1, n - 1)
    cuts = [(n - 2) * i // (count - 2) for i in range(count - 1)] if count > 2 else []
    picked = [draw.choice(inner[a:b]) for a, b in zip(cuts, cuts[1:], strict=False)]
    return (values[0], *(values[i] for i in picked), values[-1])


def settings(spec: Spec, preset: Preset, seed: int) -> tuple[Setting, ...]:
    """The row's settings at the preset, each crossed with every stop overlay; a row with no
    ranges is refused, and so is one over the budget, naming the row and the budget."""
    if not spec.ranges:
        raise ValueError(f"spec {spec.name}: no ranges, so no presets")
    kept = [spread(v, preset.value, seed + i) for i, v in enumerate(spec.ranges.values())]
    made: list[Setting] = []
    for values in filter(spec.ordered, product(*kept)):
        made.extend(Setting(values, stop) for stop in Overlay)
        if len(made) > BUDGET:
            raise ValueError(f"spec {spec.name}: {preset.name.lower()} is over {BUDGET} settings")
    return tuple(made)
