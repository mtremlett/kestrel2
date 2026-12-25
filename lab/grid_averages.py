"""grid_averages - his three exponential-average families in the fast engine's shape (RB-824):
for a block of settings at once (rows) and every bar (columns), whether each would enter if out
and stay if in, as the lab's own rows `ema_cross`, `triple_ema_stack` and
`price_vs_ema_vs_time` decide a bar at a time. An average is seeded, as the desk's is, with the
plain mean of its first closes, so no bar before a setting's longest look-back trades. The desk
works in exact decimals and this in floating point, so a comparison nearer than `grid.MARGIN`
of its size is refused with `grid.TooClose` for the desk's own engine.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from lab.grid import MARGIN, Bools, Floats, Prices, TooClose


def _averages(close: Floats, lengths: Sequence[int]) -> dict[int, Floats]:
    """Each length's exponential average of the closes after every bar, NaN until seeded."""
    sizes = np.array(sorted(set(lengths)), dtype=np.float64)
    sums, weight = np.cumsum(close), 2 / (sizes + 1)
    table = np.full((len(sizes), len(close)), np.nan)
    value = np.full(len(sizes), np.nan)
    for bar, price in enumerate(close.tolist()):
        value = np.where(sizes == bar + 1, sums[bar] / sizes, value + (price - value) * weight)
        table[:, bar] = value
    return dict(zip((int(size) for size in sizes), table, strict=True))


def _gap(higher: Floats, lower: Floats) -> Floats:
    """How far the first is over the second, once its sign is trusted wherever both are known."""
    gap = higher - lower
    if (np.abs(gap) < MARGIN * (np.abs(higher) + np.abs(lower))).any():
        raise TooClose("two averages too close for floating point to call")
    return gap


def ema_cross(p: Prices, settings: Sequence[tuple[int, ...]]) -> tuple[Bools, Bools]:
    """Enter on the bar the `fast` average crosses over the `slow`, having been at or under it
    the bar before; stay until the bar it crosses under, having been at or over it."""
    ema = _averages(p.close, [n for setting in settings for n in setting])
    gaps = np.array([_gap(ema[fast], ema[slow]) for fast, slow in settings])
    gaps = gaps.reshape(len(settings), len(p.close))
    before = np.c_[np.full(len(settings), np.nan), gaps[:, :-1]]
    return (before <= 0) & (gaps > 0), ~((before >= 0) & (gaps < 0))


def triple_ema_stack(p: Prices, settings: Sequence[tuple[int, ...]]) -> tuple[Bools, Bools]:
    """Enter, and stay, while the `a` average is over the `b` and that over the `c`."""
    ema = _averages(p.close, [n for setting in settings for n in setting])
    stacked = np.array(
        [(_gap(ema[a], ema[b]) > 0) & (_gap(ema[b], ema[c]) > 0) for a, b, c in settings]
    ).reshape(len(settings), len(p.close))
    seeded = np.array([~np.isnan(ema[max(s)]) for s in settings]).reshape(stacked.shape)
    return stacked, stacked | ~seeded


def price_vs_ema_vs_time(p: Prices, settings: Sequence[tuple[int, ...]]) -> tuple[Bools, Bools]:
    """Enter on a close over its `n` average; stay until a close under it."""
    ema = _averages(p.close, [n for (n,) in settings])
    gaps = np.array([_gap(p.close, ema[n]) for (n,) in settings])
    gaps = gaps.reshape(len(settings), len(p.close))
    return gaps > 0, ~(gaps < 0)
