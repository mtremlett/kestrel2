"""judge_tries - HOW MANY RULES WERE EVER TRIED, AND THE LUCK MARK THAT COUNT SETS.

A try is one rule with its settings. The line it was run on, the fold and the window never make
another: a rule run on ten lines is one try, and the same rule recorded twice is one. The mark is
3.16, or the figure that leaves a 5% chance over every rule tried when that is higher. It sees what
it is handed and nothing else of the desk. The stop on a figure too good and the pass are another
card's."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from statistics import NormalDist

FLOOR_MARK = 3.16  #: the mark whatever the count
UNNAMED_SPAN = "1d"  #: the timeframe of a record that names none
CHANCE = 0.05  #: the chance, over every rule tried, that a rule of no skill reaches the mark


@dataclass(frozen=True)
class Try:
    """One run on record: the rule, its settings (name and value, any order), and where it ran.
    The rule, its settings and its timeframe make a try; the rest is carried to be left out."""

    rule: str
    settings: tuple[tuple[str, float | str], ...]
    line: str = ""
    fold: int = 0
    window: str = ""
    span: str = ""  #: the timeframe; none named is a daily one


def _key(t: Try) -> tuple[str, tuple[tuple[str, float | str], ...], str]:
    """A try's identity: rule, sorted settings, timeframe (none named is daily)."""
    return (t.rule, tuple(sorted(t.settings)), t.span or UNNAMED_SPAN)


def count(record: Iterable[Try]) -> int:
    """Rules with settings and timeframe, each once: never a line, a fold or a window."""
    return len({_key(t) for t in record})


def count_for_one_ticker(record: Iterable[Try]) -> int:
    """The count a winner picked for one ticker faces: each ticker's tries, once each."""
    return len({(*_key(t), t.line) for t in record})


def mark(tries: int) -> float:
    """The luck mark for `tries` rules: 3.16, or the one-sided figure at 5% shared over all of them
    when that is higher."""
    if tries < 1:
        raise ValueError(f"{tries} rules tried, a mark needs at least one")
    return max(FLOOR_MARK, NormalDist().inv_cdf(1 - CHANCE / tries))
