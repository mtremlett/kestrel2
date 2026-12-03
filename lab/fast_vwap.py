"""fast_vwap - the fast engine's firing of the VWAP blocks (`lab.block_vwap`), kept apart from
`lab.fast` (which has no room). Each bar's anchor is found on whole arrays; the sums since it
are worked in Python's whole numbers (the prices are whole numbers of a place, the volumes
whole), so `3 * close * volume < worth` is exact. A price or volume past 2**53 (which floating
point cannot hold whole), or a sum past `DESK` (where the desk's own decimals round), is
refused with `TooClose`."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import accumulate

import numpy as np

from lab.fast_bands import Params
from lab.grid import DESK, EXACT, Bools, Floats, Prices, TooClose, _windows


def _under(p: Prices, volumes: Floats, anchors: Sequence[int | None]) -> Bools:
    """Whether each close is under the VWAP of the bars from its anchor (None: none yet) to it."""
    if max(p.largest.max(initial=0), volumes.max(initial=0)) >= EXACT:
        raise TooClose("a price or volume too long for floating point to hold whole")
    high, low, close, volume = (
        a.astype(np.int64).tolist() for a in (p.high, p.low, p.close, volumes)
    )
    worth = [
        0,
        *accumulate((h + lo + c) * v for h, lo, c, v in zip(high, low, close, volume, strict=True)),
    ]
    held = [0, *accumulate(volume)]
    if 3 * max(high, default=0) * held[-1] >= DESK:  # bounds every sum and product below
        raise TooClose("prices times volumes too long for the desk's own sums to be exact")
    return np.array(
        [
            at is not None and 3 * close[n] * (held[n + 1] - held[at]) < worth[n + 1] - worth[at]
            for n, at in enumerate(anchors)
        ],
        dtype=np.bool_,
    )


def _periods(keys: Floats) -> list[int]:
    """Each bar's period's first bar, a period being a run of one key."""
    out: list[int] = []
    for n, key in enumerate(keys.tolist()):
        out.append(out[-1] if n and key == keys[n - 1] else n)
    return out


def under_vwap(p: Prices, volumes: Floats, days: Floats, params: Params) -> Bools:  # noqa: ARG001 - no settings
    """Whether the close is under the session's VWAP, a session being a day (`days` ordinals)."""
    return _under(p, volumes, _periods(days))


def under_week_vwap(p: Prices, volumes: Floats, days: Floats, params: Params) -> Bools:  # noqa: ARG001 - no settings
    """Whether the close is under the VWAP since the week's first bar (weeks from Monday)."""
    return _under(p, volumes, _periods(days - (days + 6) % 7))


def _swing(p: Prices, volumes: Floats, n: int, high: bool) -> Bools:
    """Under the VWAP from the latest bar of the n-bar lowest low (or highest high)."""
    levels = -p.high if high else p.low
    anchors: list[int | None] = [None] * min(n - 1, len(levels))
    if len(levels) >= n:
        latest = n - 1 - np.argmin(_windows(levels, n)[:, ::-1], axis=1)
        anchors += (np.arange(len(latest)) + latest).tolist()
    return _under(p, volumes, anchors)


def under_low_vwap(p: Prices, volumes: Floats, days: Floats, params: Params) -> Bools:  # noqa: ARG001 - the days unread
    """Whether the close is under the VWAP anchored to the last `n`-bar swing low."""
    return _swing(p, volumes, int(params["n"]), high=False)


def under_high_vwap(p: Prices, volumes: Floats, days: Floats, params: Params) -> Bools:  # noqa: ARG001 - the days unread
    """Whether the close is under the VWAP anchored to the last `n`-bar swing high."""
    return _swing(p, volumes, int(params["n"]), high=True)
