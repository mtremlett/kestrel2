"""Each single-share author's rule, point by point: same as the author, different or left open.

A rule that carries the author's name may differ from him on no point, unless its name says it
is after him (his words of 25 Dec, RB-859).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

POINTS = ("market", "bars", "entry", "exit", "stop", "sizing", "holding time", "filters")


class Point(Enum):
    """How one point of the desk's rule stands against the author's."""

    SAME = "same"
    DIFFERENT = "different"
    OPEN = "open"


@dataclass(frozen=True)
class Row:
    """One rule set against its author: all eight points marked, the name honest."""

    rule: str
    author: str
    points: Mapping[str, Point]

    def __post_init__(self) -> None:
        """Refuse a missing or unknown point, and the author's name on a rule that differs."""
        missing = [p for p in POINTS if p not in self.points]
        if missing:
            raise ValueError(f"{self.rule}: lacks point(s) {', '.join(missing)}")
        unknown = sorted(set(self.points) - set(POINTS))
        if unknown:
            raise ValueError(f"{self.rule}: unknown point(s) {', '.join(unknown)}")
        unmarked = [p for p in POINTS if not isinstance(self.points[p], Point)]
        if unmarked:
            raise ValueError(f"{self.rule}: point(s) {', '.join(unmarked)} not marked as a Point")
        differs = [p for p in POINTS if self.points[p] is Point.DIFFERENT]
        named = self.author.lower() in self.rule.lower()
        after = f"after {self.author}".lower() in self.rule.lower()
        if differs and named and not after:
            raise ValueError(
                f"{self.rule}: bears {self.author}'s name but differs on {', '.join(differs)};"
                f" name it after {self.author}"
            )
