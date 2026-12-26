"""Single shares ranked by their gain over a span of sessions, from one day's prices alone."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence


def ranked(closes: Mapping[str, Sequence[float]], day: int, back: int) -> list[str]:
    """Names from the largest gain over `back` sessions to `day`, ties by name.

    A share without a finite close on both `day` and `back` sessions before it is left out.
    """
    if back < 1:
        raise ValueError(f"span of {back} sessions; it must be at least one")
    start = day - back
    if start < 0:
        return []
    gains: list[tuple[float, str]] = []
    for name, bars in closes.items():
        first, last = bars[start], bars[day]
        if math.isfinite(first) and math.isfinite(last) and first > 0:
            gains.append((-(last / first), name))
    return [name for _, name in sorted(gains)]
