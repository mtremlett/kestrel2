"""His RSI range rule for the fast grid engine, at any length and pair of levels (RB-826).

In the market once Wilder's RSI is under the oversold level, until it is over the overbought
level, as the lab's `RsiUnder` and `RsiOver` blocks hold it: a line with no loss yet reads 100,
and an RSI called too close for floating point is refused with `TooClose`, never guessed.
"""

from __future__ import annotations

import numpy as np

from lab.grid import MARGIN, Bools, Floats, Prices, TooClose, _wilder


def _side(gain: Floats, loss: Floats, level: int, under: bool) -> Bools:
    """Whether each RSI is under (`under`) or over `level`: gain against loss, never divided."""
    left, right = gain * (100 - level), loss * level
    near = (np.abs(left - right) < MARGIN * (left + right)) & (loss > 0)
    if near.any():
        raise TooClose(f"an RSI too close to {level} for floating point to call")
    lost = loss > 0  #: with nothing lost the RSI is 100: over any level, under none
    return lost & (left < right) if under else ~lost | (left > right)


def rsi_range(p: Prices, n: int, oversold: int, overbought: int) -> Bools:
    """In the market after each bar: the latest of 'under oversold' (in) and 'over overbought'
    (out) a bar has shown, false before the RSI's `n` changes are in."""
    change, total = np.diff(p.close), len(p.close)
    held = np.zeros(total, dtype=np.bool_)
    if len(change) < n:
        return held
    gain, loss = _wilder(np.maximum(change, 0), n), _wilder(np.maximum(-change, 0), n)
    low, high = _side(gain, loss, oversold, True), _side(gain, loss, overbought, False)
    bar = np.arange(len(gain))
    last = np.maximum.accumulate(np.where(low | high, bar, -1))
    held[n:] = (last >= 0) & low[last]
    return held
