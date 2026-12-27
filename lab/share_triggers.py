"""A single share's breakout days, read from its own bars alone.

A day breaks out when its close tops the highest high of the ``back`` sessions before it: the
base high that a breakout, a pivot or a 20- or 55-day high buys on. A day with fewer than
``back`` sessions behind it never fires, and only bars up to a day decide it.
"""

from __future__ import annotations

from collections.abc import Sequence


def breakouts(high: Sequence[float], close: Sequence[float], back: int) -> list[int]:
    """Return the index of every session whose close tops the prior ``back`` sessions' high."""
    if back < 1:
        raise ValueError(f"look-back {back} is under one session")
    if len(high) != len(close):
        raise ValueError(f"{len(high)} highs against {len(close)} closes")
    return [d for d in range(back, len(close)) if close[d] > max(high[d - back : d])]
