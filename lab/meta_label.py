"""The second judge: size each trade by its chance of winning, judged out of sample.

A trade carries one number known at its moment (`feature`) and its result after costs
(`gain`). The judge is fitted on the earlier trades only: the feature's in-sample median
splits them in two, and each side's win rate (with one pseudo-win and one pseudo-loss)
is its chance. A later trade is sized chance over the in-sample win rate, so a side that
wins more than usual is bought bigger and one that wins less, smaller. It is told, never
a gate: nothing here puts a sized trade on the desk.
"""

from dataclasses import dataclass
from statistics import median


@dataclass(frozen=True)
class Trade:
    """One trade: what was known when it was made, and what it earned after costs."""

    feature: float
    gain: float


@dataclass(frozen=True)
class MetaLabel:
    """The fitted judge: the split and the chance of a win on each side of it."""

    split: float
    chance_below: float
    chance_above: float
    base_chance: float

    def size(self, feature: float) -> float:
        """The size of a trade made with this feature: its chance over the usual one."""
        chance = self.chance_above if feature > self.split else self.chance_below
        return chance / self.base_chance


@dataclass(frozen=True)
class Told:
    """The sized book told beside the flat one, on trades the judge never saw."""

    flat_gain: float
    sized_gain: float
    trades: int


def _chance(trades: list[Trade]) -> float:
    return (sum(t.gain > 0 for t in trades) + 1) / (len(trades) + 2)


def fit(trades: list[Trade]) -> MetaLabel:
    """Fit the judge on in-sample trades; refuse a book too short to split."""
    if len(trades) < 4:
        raise ValueError(f"meta label needs 4 trades or more to fit, got {len(trades)}")
    split = median(t.feature for t in trades)
    below = [t for t in trades if t.feature <= split]
    above = [t for t in trades if t.feature > split]
    if not below or not above:
        raise ValueError(
            f"meta label cannot split {len(trades)} trades on one feature value {split}"
        )
    return MetaLabel(split, _chance(below), _chance(above), _chance(trades))


def tell(trades: list[Trade], in_sample: int) -> Told:
    """Fit on the first `in_sample` trades and size only the trades after them."""
    judge = fit(trades[:in_sample])
    unseen = trades[in_sample:]
    return Told(
        flat_gain=sum(t.gain for t in unseen),
        sized_gain=sum(t.gain * judge.size(t.feature) for t in unseen),
        trades=len(unseen),
    )
