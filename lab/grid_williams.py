"""grid_williams - his Williams %R mean reversion on the fast grid engine: for many settings at
once (settings by bars), whether the rule would buy if out and stay if in after every bar,
holding what the lab's own rule (`close_near_range_low` and `close_near_range_high`) holds.
Floating point that cannot call a level refuses with `grid.TooClose`, never guesses."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from lab.grid import Bools, Floats, Prices, _late, _rows, _sure, _windows


def _near(p: Prices, ranges: tuple[Floats, Floats], pct: int, from_top: bool) -> Bools:
    """Whether each close lies within `pct` per cent of its window's range, from the top or the
    bottom: false before the window fills and where the range is flat."""
    top, bottom = ranges
    close = p.close[len(p.close) - len(top) :]
    gap = top - close if from_top else close - bottom
    left, right = 100 * gap, pct * (top - bottom)
    size = np.abs(left) + right
    ranged = top > bottom
    margin = np.zeros(len(top))
    margin[ranged] = _sure(p, (right - left)[ranged], size[ranged], size[ranged])
    return _late(len(p.close) - len(top), ranged & (margin >= 0), len(p.close))


def williams_r(p: Prices, settings: Sequence[tuple[int, ...]]) -> tuple[Bools, Bools]:
    """Buy while the close is within `low` per cent of the `n`-bar range from its bottom (his
    minus 90 is 10); stay until it is within `high` per cent of it from its top."""
    ranges = {
        n: (_windows(p.high, n).max(axis=1), _windows(p.low, n).min(axis=1))
        for n in {n for n, *_ in settings}
    }
    enter = [_near(p, ranges[n], low, from_top=False) for n, low, _ in settings]
    leave = [_near(p, ranges[n], high, from_top=True) for n, _, high in settings]
    return _rows(enter, len(p.close)), ~_rows(leave, len(p.close))
