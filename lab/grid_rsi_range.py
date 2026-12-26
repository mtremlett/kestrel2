"""His RSI range rule for many settings at once on whole arrays, in a file of its own (RB-826).

A setting is an RSI length, an oversold and an overbought level: out of the market it buys on a
bar whose Wilder RSI is under the oversold level, in it stays until the RSI is over the overbought
level. This reads nothing of the fast engine; it answers, bar by bar and reading no later bar, the
two questions the rule asks, and marks a bar unsure where floating point cannot call a level.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

Bools = NDArray[np.bool_]
Setting = tuple[int, int, int]  #: RSI length, oversold level, overbought level
_CLOSE_DOUBT = 16 * np.finfo(np.float64).eps  #: rounding doubt of one close, times a margin


def _averages(close: NDArray[np.float64], length: int) -> tuple[NDArray[np.float64], ...]:
    """Wilder's average gain and loss at each bar from `length` on (earlier bars are zero)."""
    change = np.diff(close, prepend=close[:1])
    out = []
    for side in (change, -change):
        part, mean = np.maximum(side, 0.0), np.zeros(len(close))
        if length < len(close):
            mean[length] = part[1 : length + 1].sum() / length
            for bar in range(length + 1, len(close)):
                mean[bar] = (mean[bar - 1] * (length - 1) + part[bar]) / length
        out.append(mean)
    return tuple(out)


def _gap(
    gain: NDArray[np.float64], loss: NDArray[np.float64], level: int, doubt: NDArray[np.float64]
) -> tuple[NDArray[np.float64], Bools]:
    """Per bar: the RSI's distance over `level` (negative when under), and whether floating
    point cannot call its sign. Nothing lost is an RSI of exactly 100, never in doubt."""
    gap = gain * (100 - level) - loss * level
    return gap, (np.abs(gap) <= doubt * 100) & (loss != 0.0)


def family(close: NDArray[np.float64], settings: Sequence[Setting]) -> tuple[Bools, Bools, Bools]:
    """One row per setting: buys if out (RSI under oversold), stays if in (not over overbought),
    and the bars floating point cannot call; false before the RSI exists."""
    shape = (len(settings), len(close))
    enter, stay, unsure = (np.zeros(shape, dtype=np.bool_) for _ in range(3))
    biggest = np.maximum.accumulate(np.abs(close))
    for row, (length, under, over) in enumerate(settings):
        if length < 1 or not 0 < under < 100 or not 0 < over < 100:
            raise ValueError(f"RSI range setting {(length, under, over)} is out of range")
        gain, loss = _averages(close, length)
        doubt = _CLOSE_DOUBT * (length + 4) * biggest
        low, low_doubt = _gap(gain, loss, under, doubt)
        high, high_doubt = _gap(gain, loss, over, doubt)
        live, lost = np.arange(len(close)) >= length, loss != 0.0
        enter[row] = live & lost & (low < 0)
        stay[row] = live & lost & (high <= 0)
        unsure[row] = live & (low_doubt | high_doubt)
    return enter, stay, unsure
