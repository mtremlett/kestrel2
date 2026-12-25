"""On-balance volume trend for the fast grid engine, a block of lengths on whole arrays (RB-833).

In the market after a bar when running on-balance volume stands above its own exponential
average of that length, and out before the length has passed. A line whose volume is missing
or below nothing is refused by name, never guessed.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray


class VolumeRefused(ValueError):
    """A line's volume is missing or not to be trusted."""


def obv_held(
    name: str,
    close: NDArray[np.float64],
    volume: NDArray[np.float64],
    lengths: Sequence[int],
) -> NDArray[np.bool_]:
    """One row per length: True after each bar on-balance volume is above its average."""
    if len(volume) != len(close):
        raise VolumeRefused(f"{name}: {len(volume)} volumes for {len(close)} closes")
    bad = ~np.isfinite(volume) | (volume < 0)
    if bad.any():
        raise VolumeRefused(f"{name}: volume missing or below nothing at bar {int(bad.argmax())}")
    if min(lengths, default=1) < 1:
        raise ValueError(f"on-balance volume length must be at least 1, got {min(lengths)}")
    steps = np.zeros(len(close))
    steps[1:] = np.sign(np.diff(close)) * volume[1:]
    obv = np.cumsum(steps)
    alpha = 2.0 / (np.asarray(lengths, dtype=np.float64) + 1.0)
    ema = np.zeros(len(lengths))
    out = np.zeros((len(lengths), len(close)), dtype=np.bool_)
    for t in range(len(close)):
        ema = obv[t] if t == 0 else ema + alpha * (obv[t] - ema)
        out[:, t] = obv[t] > ema
    for row, length in enumerate(lengths):
        out[row, : length - 1] = False
    return out
