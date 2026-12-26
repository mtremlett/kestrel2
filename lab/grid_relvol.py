"""grid_relvol - his relative-volume breakout on whole arrays, for many settings at once (RB-833).

The rule buys on a bar whose volume is over a multiple of the mean volume of the bars before it
and whose close is over the highest high of the bars before it, never before both lengths have
passed. Worked in whole numbers, so exact: prices become whole numbers of the line's last
decimal place, and the mean is never divided out. A bar with no volume is refused by the line's
name, never guessed, as are numbers too large for the arrays to hold exactly.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from desk.store import Bar

#: Whole numbers below this, and every product formed of them here, are held exactly.
WHOLE_ROOM = 2**62


def _whole(name: str, values: Sequence[Decimal]) -> NDArray[np.int64]:
    """Prices as whole numbers of one shared last decimal place, or the line refused by name."""
    ratios = [value.as_integer_ratio() for value in values]
    step = math.lcm(*(bottom for _, bottom in ratios))
    whole = [top * (step // bottom) for top, bottom in ratios]
    if max(map(abs, whole), default=0) >= WHOLE_ROOM:
        raise ValueError(f"{name}: a price too long to compare exactly")
    return np.array(whole, dtype=np.int64)


def rel_volume_breakout(
    name: str, bars: Sequence[Bar], settings: Sequence[tuple[int, Decimal, int]]
) -> NDArray[np.bool_]:
    """Whether the rule buys, a row for each (volume bars, multiple, high bars), a column a bar."""
    if gap := next((bar.day for bar in bars if bar.volume <= 0), None):
        raise ValueError(f"{name}: no volume on {gap}, so its relative volume cannot be told")
    volume = np.array([bar.volume for bar in bars], dtype=np.int64)
    summed = np.concatenate(([0], np.cumsum(volume)))
    high, close = _whole(name, [b.high for b in bars] + [b.close for b in bars]).reshape(2, -1)
    out = np.zeros((len(settings), len(bars)), dtype=bool)
    for row, (m, k, h) in enumerate(settings):
        multiple = Fraction(k)
        if m < 1 or h < 1 or multiple <= 0:
            raise ValueError(
                f"{name}: the setting {(m, k, h)} is not a length, a multiple, a length"
            )
        start = max(m, h)
        if start >= len(bars):
            continue
        if int(summed[-1]) * max(m * multiple.denominator, multiple.numerator) >= WHOLE_ROOM:
            raise ValueError(f"{name}: volumes too large to compare exactly at {(m, k, h)}")
        before = summed[start:-1] - summed[start - m : -1 - m]
        loud = volume[start:] * (m * multiple.denominator) > before * multiple.numerator
        highest = sliding_window_view(high, h).max(axis=1)[start - h : len(bars) - h]
        out[row, start:] = loud & (close[start:] > highest)
    return out
