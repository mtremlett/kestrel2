"""His RSI range rule for the fast grid engine, on whole arrays (RB-826).

Bought while Wilder's RSI is under the oversold level, sold while it is over the overbought
level, held between: the answer of the lab's `RsiUnder` and `RsiOver` blocks walked a bar at a
time. A level floating point cannot call is refused, never guessed.
"""

from __future__ import annotations

import numpy as np

from lab.grid import MARGIN, Bools, Floats, Prices, TooClose


def _smoothed(values: Floats, n: int) -> Floats:
    """Wilder's `n`-bar average of `values`, from the bar that completes its first `n`."""
    out = np.empty(len(values) - n + 1)
    out[0] = values[:n].sum() / n
    for k, value in enumerate(values[n:].tolist(), 1):
        out[k] = (out[k - 1] * (n - 1) + value) / n
    return out


def _side(gain: Floats, loss: Floats, unlost: Bools, pct: int, over: bool) -> Bools:
    """Whether the RSI is over (or under) `pct` after each read bar; 100 while nothing is lost."""
    gap = gain * (100 - pct) - loss * pct
    if (~unlost & (np.abs(gap) < MARGIN * (gain + loss) * 100)).any():
        raise TooClose(f"an RSI too close to {pct} for floating point to call")
    if over:
        return unlost | (gap > 0)
    return ~unlost & (gap < 0)


def rsi_range(p: Prices, n: int, oversold: int, overbought: int) -> Bools:
    """In the market after each bar: in under `oversold`, out over `overbought`, else as before."""
    close = p.close
    total = len(close)
    out = np.zeros(total, dtype=np.bool_)
    change = np.diff(close)
    if n < 1 or len(change) < n:
        return out
    gain, loss = _smoothed(np.maximum(change, 0), n), _smoothed(np.maximum(-change, 0), n)
    unlost = np.logical_and.accumulate(change >= 0)[n - 1 :]
    low = _side(gain, loss, unlost, oversold, over=False)
    high = _side(gain, loss, unlost, overbought, over=True)
    held = False
    for k, (buy, sell) in enumerate(zip(low.tolist(), high.tolist(), strict=True), n):
        held = (held and not sell) or (not held and buy)
        out[k] = held
    return out
