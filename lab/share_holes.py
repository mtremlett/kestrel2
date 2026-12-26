"""An answer judged on shares that still trade today, with the companies it is missing (RB-859).

The store holds prices only for companies alive today, so a strategy's list as it stood names
companies the store lacks. Each missing company is charged a full stop on every trade it would
have made, the bound figure, and the answer earns a paper trial only when none is missing.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Holes:
    """The companies of a strategy's list the store lacks, and how many the list named."""

    missing: tuple[str, ...]
    of: int

    @property
    def earns_trial(self) -> bool:
        """An answer on today's shares may earn a paper trial only when no company is missing."""
        return not self.missing

    def bound(self, gain: float, trades_a_name: float, stop: float) -> float:
        """The yearly gain less, for each missing company, its trades a year times a full stop."""
        return gain - len(self.missing) * trades_a_name * stop

    def words(self, gain: float, trades_a_name: float, stop: float) -> str:
        """The design's sentence: both counts, the missing names and both figures."""
        names = ", ".join(self.missing) if self.missing else "none"
        low = self.bound(gain, trades_a_name, stop)
        return (
            f"Judged on shares that still trade today: {len(self.missing)} of {self.of}"
            f" companies missing ({names}); gain {gain:.2%} a year, {low:.2%}"
            f" if each missing company lost its full stop on every trade"
            f"{'' if self.earns_trial else '; no paper trial'}."
        )


def holes(named: tuple[str, ...], held: tuple[str, ...]) -> Holes:
    """The list's companies the store lacks; a held company off the list is refused by name."""
    off = sorted(set(held) - set(named))
    if off:
        raise ValueError(f"held companies not on the strategy's list: {', '.join(off)}")
    have = set(held)
    return Holes(missing=tuple(n for n in named if n not in have), of=len(named))


@dataclass(frozen=True)
class Year:
    """One year of an answer: its gain, its names with and without prices, the priced trades."""

    gain: float
    priced: int
    missing: int
    trades: int


def bound(years: list[Year], risk: float) -> float:
    """The gain less a full stop on each trade a missing name would make at the priced rate."""
    blind = [y for y in years if y.priced <= 0]
    if blind:
        raise ValueError(f"a year with no priced names cannot be bounded: {blind[0]}")
    return sum(y.gain - y.missing * y.trades / y.priced * risk for y in years)


def sentence(missing: int, named: int, gain: float, bound: float) -> str:
    """The words beside every single-share figure: the holes, the figure and its harsh bound."""
    return (
        f"Judged on shares that still trade today: {missing} of {named} named companies have"
        f" no prices; gain {gain:.1%}, {bound:.1%} if each lost its full stop every time."
    )
