"""fast_trend - the fast engine's firing of the spec book's trend family (`lab.block_trend`), on
whole arrays and sure of every comparison (a close call raises `TooClose`), and the family's own
table, which `lab.fast` spreads into its one list of firings."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np

from lab.fast_bands import Params
from lab.fast_parts import Fire, _ema
from lab.grid import Bools, Floats, Prices, _late, _sure, _wilder


def _gap(p: Prices, n: int, slow: int) -> Floats:
    """The `n`-bar exponential average less the `slow`-bar one, its sign sure, from the bar
    that seeds the slower."""
    first = max(n, slow)
    fast, slower = _ema(p.close, n)[first - n :], _ema(p.close, slow)[first - slow :]
    return _sure(p, fast - slower, np.abs(fast) + np.abs(slower), np.inf)


def _cross(p: Prices, params: Params, over: bool) -> Bools:
    """Whether the averages crossed on each bar: over (or under) it, at or under (at or over)
    on the bar before."""
    n, slow = int(params["n"]), int(params["slow"])
    gap = _gap(p, n, slow) if over else -_gap(p, n, slow)
    return _late(max(n, slow), (gap[1:] > 0) & (gap[:-1] <= 0), len(p.close))


def ema_cross_over(p: Prices, params: Params) -> Bools:
    """Whether the `n`-bar exponential average crossed over the `slow`-bar one, bar by bar."""
    return _cross(p, params, over=True)


def ema_cross_under(p: Prices, params: Params) -> Bools:
    """Whether the `n`-bar exponential average crossed under the `slow`-bar one, bar by bar."""
    return _cross(p, params, over=False)


def ema_stack(p: Prices, params: Params) -> Bools:
    """Whether the `a`-bar exponential average is over the `b`-bar one, and that over the
    `c`-bar one, bar by bar."""
    a, b, c = (int(params[k]) for k in "abc")
    first = max(a, b, c)
    upper = _gap(p, a, b)[first - max(a, b) :] > 0
    lower = _gap(p, b, c)[first - max(b, c) :] > 0
    return _late(first - 1, upper & lower, len(p.close))


def close_off_ema(p: Prices, params: Params) -> Bools:
    """Whether the close is more than `pct` per cent under its `n`-bar exponential average:
    100 times the average less the close, against `pct` times the average."""
    n, pct = int(params["n"]), int(params["pct"])
    close, mean = p.close[n - 1 :], _ema(p.close, n)
    left, right = 100 * (mean - close), pct * mean
    return _late(n - 1, _sure(p, left - right, left + right, np.inf) > 0, len(p.close))


def adx_over(p: Prices, params: Params) -> Bools:
    """Whether Wilder's `n`-bar average directional index is over `pct`, bar by bar: the
    smoothed up and down moves' spread over their sum, in per cent, 0 where neither moved."""
    n, pct = int(params["n"]), int(params["pct"])
    rise, fall = np.diff(p.high), -np.diff(p.low)
    up = _wilder(np.where(rise > np.maximum(fall, 0), rise, 0), n)
    down = _wilder(np.where(fall > np.maximum(rise, 0), fall, 0), n)
    both = up + down
    spread = 100 * np.abs(up - down) / np.where(both == 0, 1, both)
    adx = _wilder(spread, n)
    return _late(2 * n - 1, _sure(p, adx - pct, adx + pct, np.inf) > 0, len(p.close))


#: The family's firings by name, spread into `lab.fast.FIRES`.
TABLE: Mapping[str, Fire] = {
    "ema_cross_over": ema_cross_over,
    "ema_cross_under": ema_cross_under,
    "ema_stack": ema_stack,
    "close_off_ema": close_off_ema,
    "macd_over_zero": ema_cross_over,  #: Appel's MACD line crosses zero as its averages cross
    "macd_under_zero": ema_cross_under,
    "adx_over": adx_over,
}
