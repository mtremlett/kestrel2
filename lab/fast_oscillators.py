"""fast_oscillators - the fast engine's firing of the oscillator blocks (`lab.block_oscillators`),
on whole arrays, each compared on the same sums as the block, sure of every comparison or
refusing with TooClose; and the family's one table for `lab.fast`."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from functools import partial

from lab.fast_bands import Params
from lab.fast_parts import Fire
from lab.grid import Bools, Floats, Prices, _late, _sure, _windows


def _sums(values: Floats, n: int, over: bool) -> tuple[Floats, Floats, Floats]:
    """The windows of the last `n` values from bar n - 1, their sums, and the gap: n times the
    bar's value less the sum, turned to the side that fires."""
    window = _windows(values, n)
    total = window.sum(axis=1)
    gap = n * window[:, -1] - total
    return window, total, gap if over else -gap


def _cci(p: Prices, params: Params, over: bool) -> Bools:
    """Lambert's CCI of the last `n` bars beyond `level`: with `t` three times the typical price,
    200 n gap > 3 level times the sum of |n t - total|, sure against the sizes before the
    subtractions; no deviation, no firing."""
    n, level = int(params["n"]), int(params["level"])
    window, total, gap = _sums(p.high + p.low + p.close, n, over)
    spread = abs(n * window - total[:, None]).sum(axis=1)
    left, right = 200 * n * gap, 3 * level * spread
    whole = abs(n * window).sum(axis=1) + n * abs(total)  # the sizes before any cancellation
    size = 200 * (abs(n * window[:, -1]) + abs(total)) * n + 3 * level * whole
    return _late(n - 1, (spread > 0) & (_sure(p, left - right, size, size) > 0), len(p.close))


def _zscore(p: Prices, params: Params, over: bool) -> Bools:
    """The close's z-score of the last `n` bars beyond `z` (top / bottom): gap > 0 and
    bottom^2 n gap^2 > top^2 times the squares about the sum, sure against the sizes before the
    subtractions; a flat window fires nothing."""
    n = int(params["n"])
    top, bottom = Decimal(params["z"]).as_integer_ratio()
    window, total, gap = _sums(p.close, n, over)
    squares = ((n * window - total[:, None]) ** 2).sum(axis=1)
    side = _sure(p, gap, abs(n * window[:, -1]) + abs(total)) > 0
    left, right = bottom * bottom * n * gap * gap, top * top * squares
    apart = abs(n * window) + abs(total)[:, None]  # the sizes before any cancellation
    size = bottom * bottom * n * apart[:, -1] ** 2 + top * top * (apart**2).sum(axis=1)
    beyond = _sure(p, left - right, size, size) > 0
    return _late(n - 1, side & (squares > 0) & beyond, len(p.close))


#: The family's firings by name, spread into `lab.fast.FIRES` once.
OSCILLATOR_FIRES: Mapping[str, Fire] = {
    "cci_under": partial(_cci, over=False),
    "cci_over": partial(_cci, over=True),
    "zscore_under": partial(_zscore, over=False),
    "zscore_over": partial(_zscore, over=True),
}
