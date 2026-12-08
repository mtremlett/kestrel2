"""fast_oscillators - the fast engine's firing of the oscillator blocks (`lab.block_oscillators`),
on whole arrays, each compared on the same sums as the block, sure of every comparison or
refusing with TooClose; and the family's two tables for `lab.fast`, by prices and by volume."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from decimal import Decimal
from functools import partial

import numpy as np

from lab.block_oscillators import _Rsi
from lab.fast_bands import Params
from lab.fast_parts import Fire
from lab.grid import MARGIN, Bools, Floats, Prices, TooClose, _late, _sure, _wilder, _windows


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


def _cci_cross_over(p: Prices, params: Params) -> Bools:
    """Lambert's CCI went over `level` on the bar, read and not over it on the bar before."""
    n, over = int(params["n"]), _cci(p, params, over=True)
    fired = np.zeros(len(p.close), dtype=np.bool_)
    fired[n:] = over[n:] & ~over[n - 1 : -1]
    return fired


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


def _gains(p: Prices, n: int) -> tuple[Floats, Floats, Bools, Bools]:
    """Wilder's smoothed gain and loss of the close from bar `n`, and whether any close up to
    each has fallen, or risen: until one has, the loss, or the gain, is exactly nothing."""
    change = np.diff(p.close)
    gain, loss = _wilder(np.maximum(change, 0), n), _wilder(np.maximum(-change, 0), n)
    lost = np.maximum.accumulate(change < 0)[n - 1 :]
    gained = np.maximum.accumulate(change > 0)[n - 1 :]
    return gain, loss, lost, gained


def _rsi_over(p: Prices, params: Params) -> Bools:
    """Wilder's RSI over `pct`: (100 - pct) gain - pct loss over 0, sure against the largest
    price; with nothing lost yet it is exactly 100, over every `pct`. A bar too close to call is
    called by the block's exact RSI while the prices are whole, and refused (TooClose) if not."""
    n, pct = int(params["n"]), int(params["pct"])
    gain, loss, lost, _ = _gains(p, n)
    margin = (100 - pct) * gain - pct * loss
    if p.whole and (lost & (np.abs(margin) < MARGIN * p.largest[n:])).any():
        rsi = _Rsi(n)
        sides = (rsi.add(Decimal(int(close))) for close in p.close.tolist())
        return np.array([value is not None and value > pct for value in sides], dtype=np.bool_)
    over = ~lost
    over[lost] = _sure(p, margin[lost], p.largest[n:][lost], np.inf) > 0
    return _late(n, over, len(p.close))


def _stoch_rsi(p: Prices, params: Params, over: bool) -> Bools:
    """Chande and Kroll's Stoch RSI over (under) `pct`: 100 (RSI - lowest) - pct (highest -
    lowest) over (under) 0, over the last `n` RSIs. A window of RSIs all exactly 100 or 0 (no
    fall, or no rise, yet) is flat and fires nothing; any other spread must be sure of 0. A ratio
    of prices, it is sure only of exact changes (whole prices) and a sum the float still holds."""
    n, pct = int(params["n"]), int(params["pct"])
    gain, loss, lost, gained = _gains(p, n)
    if not p.whole or (lost & (gain + loss < np.finfo(np.float64).tiny)).any():
        raise TooClose("a Stoch RSI of changes the float cannot hold exactly")
    value = np.where(lost, 100 * gain / np.where(lost, gain + loss, 1.0), 100.0)
    window = _windows(value, n)
    high, low = window.max(axis=1), window.min(axis=1)
    spread = high - low
    exact = (~lost | ~gained).astype(np.float64)  #: an RSI of exactly 100, or 0
    flat = (spread == 0) & (_windows(exact, n).min(axis=1) > 0)
    _sure(p, spread[~flat], np.full(int((~flat).sum()), 100.0), np.inf)
    gap = (100 * (window[:, -1] - low) - pct * spread)[~flat]
    beyond = np.zeros(len(flat), dtype=np.bool_)
    beyond[~flat] = _sure(p, gap if over else -gap, np.full(len(gap), 200.0 * 100), np.inf) > 0
    return _late(2 * n - 1, beyond, len(p.close))


def _mfi(p: Prices, volumes: Floats, days: Floats, params: Params, over: bool) -> Bools:  # noqa: ARG001 - the days unread
    """Quong and Soudack's MFI over (under) `pct`: 100 rising - pct moved over (under) 0, with
    three times the typical price, so the money is a whole number while the prices are, and
    every sum under 100 moved is exact; a window with no money moved fires nothing."""
    n, pct = int(params["n"]), int(params["pct"])
    if not p.whole:
        raise TooClose("typical prices the float cannot hold exactly")
    typical = p.high + p.low + p.close
    change, flow = np.diff(typical), typical[1:] * volumes[1:]
    rose = _windows(np.where(change > 0, flow, 0.0), n).sum(axis=1)
    moved = _windows(np.where(change != 0, flow, 0.0), n).sum(axis=1)
    gap = 100 * rose - pct * moved
    beyond = _sure(p, gap if over else -gap, 100 * moved, 100 * moved) > 0
    return _late(n, (moved > 0) & beyond, len(p.close))


#: The family's firings that read the bars' volumes too, spread into `lab.fast.VOLUMED` once.
OSCILLATOR_VOLUMED: Mapping[str, Callable[[Prices, Floats, Floats, Params], Bools]] = {
    "mfi_under": partial(_mfi, over=False),
    "mfi_over": partial(_mfi, over=True),
}

#: The family's firings by name, spread into `lab.fast.FIRES` once.
OSCILLATOR_FIRES: Mapping[str, Fire] = {
    "cci_under": partial(_cci, over=False),
    "cci_over": partial(_cci, over=True),
    "cci_cross_over": _cci_cross_over,
    "zscore_under": partial(_zscore, over=False),
    "zscore_over": partial(_zscore, over=True),
    "rsi_over": _rsi_over,
    "stoch_rsi_under": partial(_stoch_rsi, over=False),
    "stoch_rsi_over": partial(_stoch_rsi, over=True),
}
