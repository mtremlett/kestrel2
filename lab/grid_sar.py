"""Wilder's parabolic stop-and-reverse for the fast grid engine, on whole arrays (RB-833).

A setting is a step and a ceiling. Every setting walks the same bars at once: the stop moves
toward the extreme by the pace, the pace grows by the step at each new extreme up to the
ceiling, the stop never passes the two bars before, and the side flips when a bar crosses it.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


def parabolic_long(
    highs: NDArray[np.float64],
    lows: NDArray[np.float64],
    closes: NDArray[np.float64],
    steps: NDArray[np.float64],
    ceilings: NDArray[np.float64],
) -> NDArray[np.bool_]:
    """One column per setting: True after each bar the rule is long; reads no later bar."""
    bars = len(highs)
    out = np.zeros((bars, len(steps)), dtype=np.bool_)
    if bars < 2:
        return out
    long_side = np.full(len(steps), closes[1] >= closes[0])
    stop = np.full(len(steps), lows[0] if closes[1] >= closes[0] else highs[0])
    extreme = np.full(len(steps), highs[1] if closes[1] >= closes[0] else lows[1])
    pace = steps.copy()
    out[1] = long_side
    for bar in range(2, bars):
        moved = stop + pace * (extreme - stop)
        moved = np.where(
            long_side,
            np.minimum(moved, min(lows[bar - 1], lows[bar - 2])),
            np.maximum(moved, max(highs[bar - 1], highs[bar - 2])),
        )
        flip = np.where(long_side, lows[bar] < moved, highs[bar] > moved)
        grown = np.where(long_side, highs[bar] > extreme, lows[bar] < extreme) & ~flip
        bar_extreme = np.where(long_side, highs[bar], lows[bar])
        flip_extreme = np.where(long_side, lows[bar], highs[bar])
        stop = np.where(flip, extreme, moved)
        extreme = np.where(flip, flip_extreme, np.where(grown, bar_extreme, extreme))
        pace = np.where(flip, steps, np.where(grown, np.minimum(pace + steps, ceilings), pace))
        long_side = long_side ^ flip
        out[bar] = long_side
    return out
