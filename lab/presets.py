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
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import combinations, product
from math import comb, prod

from lab.spec import MOST_FILTERS, Spec

BUDGET = 100_000  #: settings a pass may hold, the stop overlays counted
LEAST_FILTERS = 3  #: a combination's fewest filters (its most is the spec's)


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


#: His three stops as the block each lays over a setting and the one value of each, his 29 Nov
#: (`lab.block_stops`: fixed 3 per cent; support trail 5 bars, 0.5; ATR ratchet 14, 2, 1).
STOP_BLOCKS: Mapping[Overlay, tuple[str, Mapping[str, int | Decimal]]] = {
    Overlay.FIXED: ("fixed_stop", {"pct": Decimal(3)}),
    Overlay.SUPPORT_TRAIL: ("support_trail", {"n": 5, "pct": Decimal("0.5")}),
    Overlay.ATR_RATCHET: ("atr_ratchet", {"n": 14, "k": Decimal(2), "step": Decimal(1)}),
}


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


@dataclass(frozen=True)
class Coarse:
    """A family's first try: its settings, whether they are the whole family, and its size."""

    settings: tuple[Setting, ...]
    whole: bool
    of: int  #: the settings the whole family holds, the stops counted


def _held(spec: Spec, kept: Sequence[Sequence[int | Decimal]]) -> tuple[Setting, ...]:
    """Every setting of these values the order rule keeps, each with every stop."""
    return tuple(Setting(v, s) for v in filter(spec.ordered, product(*kept)) for s in Overlay)


def _counts(sizes: Sequence[int]) -> list[int]:
    """Values to keep of each range: as even as the budget allows, then grown while it fits."""
    room = BUDGET // len(Overlay)
    each = max(2, int(room ** (1 / len(sizes))))
    counts = [min(each, n) for n in sizes]
    for i, n in enumerate(sizes):
        while counts[i] < n and prod(counts) // counts[i] * (counts[i] + 1) <= room:
            counts[i] += 1
    return counts


def coarse(spec: Spec, seed: int) -> Coarse:
    """A family at or under the budget whole; a larger one spaced, ends of each range kept."""
    if not spec.ranges:
        raise ValueError(f"spec {spec.name}: no ranges, so no coarse pass")
    ranges = list(spec.ranges.values())
    whole = _held(spec, ranges)
    if len(whole) <= BUDGET:
        return Coarse(whole, True, len(whole))
    counts = _counts([len(v) for v in ranges])
    kept = [spread(v, c, seed + i) for i, (v, c) in enumerate(zip(ranges, counts, strict=True))]
    return Coarse(_held(spec, kept), False, len(whole))


def fine(spec: Spec, around: Setting, reach: int) -> tuple[Setting, ...]:
    """Every setting of the full ranges within `reach` places of this one on each range, with
    every stop, the order rule kept."""
    near = []
    for values, mine in zip(spec.ranges.values(), around.values, strict=True):
        at = list(values).index(mine)
        near.append(values[max(0, at - reach) : at + reach + 1])
    return _held(spec, near)


def combos(blocks: Sequence[str], seed: int) -> tuple[tuple[str, ...], ...]:
    """INDICATOR_COMBO's sets: every set of 3 to 5 distinct filter blocks, once each, in a seeded
    order; each set is a trial, crossed with every stop overlay, so more than the budget is
    refused by name (never cut), and so are fewer than 3 blocks or one named twice (named)."""
    names = sorted(set(blocks))
    if len(names) != len(blocks):
        again = sorted({b for b in blocks if blocks.count(b) > 1})
        raise ValueError(f"combos: block repeated: {', '.join(again)}")
    if len(names) < LEAST_FILTERS:
        raise ValueError(f"combos: {len(blocks)} blocks, need {LEAST_FILTERS}+ distinct")
    sizes = range(LEAST_FILTERS, MOST_FILTERS + 1)
    if sum(comb(len(names), k) for k in sizes) * len(Overlay) > BUDGET:
        raise ValueError(f"combos of {len(names)} blocks are over {BUDGET} settings")
    sets = [c for k in sizes for c in combinations(names, k)]
    random.Random(seed).shuffle(sets)  # noqa: S311 - a repeatable draw, not a secret
    return tuple(sets)
