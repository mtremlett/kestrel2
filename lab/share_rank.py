"""Single shares ranked by their gain over a span of sessions, from one day's prices alone."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from desk.store import Bar


def ranked(bars: Mapping[str, Sequence[Bar]], day: date, back: int) -> tuple[str, ...]:
    """Names from the largest gain over `back` sessions to `day`, ties by name.

    A share with no bar on `day` (not yet listed, or gone) or fewer than `back` sessions
    before it is left out; bars after `day` are never read.
    """
    if back < 1:
        raise ValueError(f"span of {back} sessions; it must be at least one")
    gains: list[tuple[Decimal, str]] = []
    for name, line in bars.items():
        upto = [bar for bar in line if bar.day <= day]
        if len(upto) <= back or upto[-1].day != day:
            continue
        first = upto[-1 - back].close
        if first <= 0:
            raise ValueError(f"{name}: close {first} on {upto[-1 - back].day} is not a price")
        gains.append((-(upto[-1].close / first), name))
    return tuple(name for _, name in sorted(gains))
