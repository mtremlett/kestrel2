"""fast_vwap - the fast engine's firing of the VWAP blocks (`lab.block_vwap`), kept apart from
`lab.fast` (which has no room). Each bar's anchor is found on whole arrays; the sums since it
are worked in Python's whole numbers (the prices are whole numbers of a place, the volumes
whole), so each test (`block_vwap.under`, `block_vwap.back`) is exact. A price or volume past
2**53 (which floating point cannot hold whole), or a product past `DESK` (where the desk's own
decimals round), is refused with `TooClose`."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from itertools import accumulate

import numpy as np

from lab.block_vwap import Test, back, under
from lab.fast_bands import Params
from lab.grid import DESK, EXACT, Bools, Floats, Prices, TooClose, _windows

Volumed = Callable[[Prices, Floats, Floats, Params], Bools]


def _fire(
    p: Prices, volumes: Floats, anchors: Sequence[int | None], test: Test, wide: int
) -> Bools:
    """Whether `test` holds of each close and the bars from its anchor (None: none yet) to it,
    its products at most `wide` times the worth since the line's first bar."""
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
    if 3 * max(high, default=0) * held[-1] * wide >= DESK:  # bounds every sum and product below
        raise TooClose("prices times volumes too long for the desk's own sums to be exact")
    fired = (
        at is not None and test(close[n], held[n + 1] - held[at], worth[n + 1] - worth[at])
        for n, at in enumerate(anchors)
    )
    return np.fromiter(fired, dtype=np.bool_, count=len(anchors))


def _anchors(anchor: str, p: Prices, days: Floats, params: Params) -> list[int | None]:
    """Each bar's anchor: its session's (a day) or week's (from Monday) first bar, or the latest
    bar of the n-bar lowest low (or highest high), none before n bars."""
    if anchor in ("session", "week"):
        keys = (days if anchor == "session" else days - (days + 6) % 7).tolist()
        out: list[int | None] = []
        for n, key in enumerate(keys):
            out.append(out[-1] if n and key == keys[n - 1] else n)
        return out
    n, levels = int(params["n"]), -p.high if anchor == "high" else p.low
    found: list[int | None] = [None] * min(n - 1, len(levels))
    if len(levels) >= n:
        latest = n - 1 - np.argmin(_windows(levels, n)[:, ::-1], axis=1)
        found += (np.arange(len(latest)) + latest).tolist()
    return found


def _vwap(anchor: str, sell: bool) -> Volumed:
    """A buy on a close `pct` per cent under the VWAP since each bar's anchor, or a sell on a
    close back at or over it."""

    def fires(p: Prices, volumes: Floats, days: Floats, params: Params) -> Bools:
        at = _anchors(anchor, p, days, params)
        if sell:
            return _fire(p, volumes, at, back, 1)
        top, bottom = Decimal(params["pct"]).as_integer_ratio()
        return _fire(p, volumes, at, under(Decimal(params["pct"])), max(100 * bottom, top))

    return fires


#: The VWAP blocks by name, each reading the bars' volumes and days (ordinals)
VWAP_FIRES: Mapping[str, Volumed] = {
    "under_vwap": _vwap("session", sell=False),
    "under_avwap_week": _vwap("week", sell=False),
    "under_avwap_low": _vwap("low", sell=False),
    "under_avwap_high": _vwap("high", sell=False),
    "back_over_vwap": _vwap("session", sell=True),
    "back_over_avwap_week": _vwap("week", sell=True),
    "back_over_avwap_low": _vwap("low", sell=True),
    "back_over_avwap_high": _vwap("high", sell=True),
}
