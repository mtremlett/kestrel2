"""His stochastic RSI mean reversion for many settings on whole arrays, in its own file (RB-879).

A setting is a length of the RSI, a buy-under and a sell-over level in per cent, and optionally
a stochastic length (RB-956): the window of the RSI's last values, the RSI length when absent.
Out of the market, buy when the RSI stands under the buy level of its window's range (0 at the
lowest, 100 at the highest); in it, stay until it stands over the sell level. A window of RSIs all
equal has no reading and does not fire. Reads no later bar, and reads nothing of the fast engine.
A bar floating point cannot call is marked unsure, never guessed.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from lab.grid_zscore import Mask

#: How near, in RSI points times per cent, a floating comparison must be to be called unsure.
_GAP_DOUBT = 1e-7

#: the two-length family's wave (`search_waves`), neighbours a tenth or more apart
STOCHASTIC_WAVES = {
    "stoch_rsi_two_lengths": {
        "values": [
            [7, 8, 9, 10, 11, 13, 15, 17, 19, 21],
            [10, 20, 30],
            [70, 80, 90],
            [7, 8, 9, 10, 11, 13, 15, 17, 19, 21],
        ]
    },
}


def _rsi(close: NDArray[np.float64], n: int) -> tuple[NDArray[np.float64], Mask]:
    """Wilder's `n`-bar RSI after each bar from the `n`th change on (100 while nothing was lost),
    and whether anything has been lost by then."""
    change = np.diff(close)
    gain, loss = np.maximum(change, 0.0), np.maximum(-change, 0.0)
    up, down = gain[:n].sum() / n, loss[:n].sum() / n
    ups, downs = [up], [down]
    for g, d in zip(gain[n:], loss[n:], strict=True):
        up, down = (up * (n - 1) + g) / n, (down * (n - 1) + d) / n
        ups.append(up)
        downs.append(down)
    gains, losses = np.array(ups), np.array(downs)
    both = gains + losses
    return np.where(losses > 0, 100.0 * gains / np.where(both > 0, both, 1.0), 100.0), losses > 0


def _readings(
    close: NDArray[np.float64], n: int, span: int, low: int, high: int
) -> tuple[Mask, Mask, Mask]:
    """Per bar from the first full window of `span` RSIs of `n` bars: whether the RSI is under
    `low` per cent of its window's range, over `high` per cent, and whether floating point cannot
    say."""
    rsi, lost = _rsi(close, n)
    win = sliding_window_view(rsi, span)
    own, lo, hi = win[:, -1], win.min(axis=1), win.max(axis=1)
    moved = sliding_window_view(np.diff(close) != 0, span - 1)[n : n + len(win)].any(axis=1)
    flat = ~moved | ~sliding_window_view(lost, span).any(axis=1) | ~(win > 0).any(axis=1)
    rise = 100.0 * (own - lo)
    under, over = rise - low * (hi - lo), rise - high * (hi - lo)
    unsure = ~flat & ((np.abs(under) <= _GAP_DOUBT) | (np.abs(over) <= _GAP_DOUBT))
    return ~flat & (under < 0), ~flat & (over > 0), unsure


def family(
    close: NDArray[np.float64], settings: Sequence[tuple[int, ...]]
) -> tuple[Mask, Mask, Mask]:
    """One row per (length, buy under, sell over[, stochastic length]) setting: whether the rule
    would buy if out, whether it stays if in, and whether the bar is unsure. The first reading
    comes after the RSI's length and the window's together, or twice the length when absent."""
    shape = (len(settings), len(close))
    enter, unsure = np.zeros(shape, dtype=np.bool_), np.zeros(shape, dtype=np.bool_)
    stay = np.ones(shape, dtype=np.bool_)
    for row, setting in enumerate(settings):
        length, low, high, *window = setting
        if len(window) > 1:
            raise ValueError(f"stochastic RSI setting {setting} has more than four numbers")
        span = window[0] if window else length
        if length < 2:
            raise ValueError(f"stochastic RSI length must be at least 2, got {length}")
        if span < 2:
            raise ValueError(f"stochastic length must be at least 2, got {span}")
        if len(close) < length + span:
            continue
        buy, leave, doubt = _readings(close, length, span, low, high)
        first = length + span - 1
        enter[row, first:], stay[row, first:], unsure[row, first:] = buy, ~leave, doubt
    return enter, stay, unsure
