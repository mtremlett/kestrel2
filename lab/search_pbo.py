"""search_pbo - HOW MUCH OF A FAMILY'S BEST IS LUCK, told three ways, beside the luck rung's bound.

Holm's step-down keeps a winner or drops it from the family's chances; the Benjamini-Yekutieli
share is how many of the passes at the family's bar luck alone would give; and the probability
of backtest overfitting (combinatorially symmetric cross-validation) cuts the family's daily
results in stretches and ranks each half-and-half split's in-sample best out of sample. Never
per rule. None of it loosens a pass: the luck rung's bound (`lab/luck.py`) is untouched.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations

from lab.luck import FAMILY

STRETCHES = 16  #: the daily results are cut in this many equal stretches


@dataclass(frozen=True)
class Told:
    """A family's three answers."""

    kept: tuple[bool, ...]  #: per trial, in the order given: kept by the step-down
    false_share: float  #: of the passes at the bar, the share luck alone would give, at most 1
    overfit: float  #: the chance a split's in-sample best ranks at or below the median unseen


def step_down(chances: Sequence[float], level: float = FAMILY) -> tuple[bool, ...]:
    """Holm: the smallest chance must beat level/m, the next level/(m-1), and so on; the first
    to fail drops itself and every larger chance."""
    order = sorted(range(len(chances)), key=lambda i: chances[i])
    kept = [False] * len(chances)
    for place, i in enumerate(order):
        if chances[i] > level / (len(chances) - place):
            break
        kept[i] = True
    return tuple(kept)


def false_share(chances: Sequence[float], level: float = FAMILY) -> float:
    """Benjamini-Yekutieli: luck alone gives m x level passes, whatever the trials' ties, and
    the harmonic sum widens that for trials that lean on one another."""
    passes = sum(c <= level for c in chances)
    harmonic = sum(1 / n for n in range(1, len(chances) + 1))
    return min(1.0, len(chances) * level * harmonic / passes) if passes else 0.0


def overfitting(days: Sequence[Sequence[float]]) -> float:
    """Each trial's daily results (equal lengths, two trials at least): in each choice of half
    the stretches as in-sample, the in-sample best's mean on the other half is ranked among
    the trials; the share of splits where that rank is at or below the median."""
    size = len(days[0]) // STRETCHES
    if len(days) < 2 or size < 1 or any(len(d) != len(days[0]) for d in days):
        raise ValueError("overfitting needs two trials of equal length, a day at least a stretch")
    sums = [[sum(d[s * size : (s + 1) * size]) for s in range(STRETCHES)] for d in days]
    splits = list(combinations(range(STRETCHES), STRETCHES // 2))
    bad = 0
    for ins in splits:
        out = [s for s in range(STRETCHES) if s not in ins]
        inside = [sum(row[s] for s in ins) for row in sums]
        best = max(range(len(sums)), key=lambda i: inside[i])
        unseen = [sum(row[s] for s in out) for row in sums]
        below = sum(u < unseen[best] for u in unseen) + sum(u == unseen[best] for u in unseen) / 2
        bad += below / len(sums) <= 0.5
    return bad / len(splits)


def tell(chances: Sequence[float], days: Sequence[Sequence[float]]) -> Told:
    """The family's three answers from its trials' chances and daily results."""
    return Told(step_down(chances), false_share(chances), overfitting(days))
