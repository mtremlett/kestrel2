"""fast_trend - the fast engine's firing of the spec book's trend family (`lab.block_trend`), on
whole arrays and sure of every comparison (a close call raises `TooClose`), and the family's own
table, which `lab.fast` spreads into its one list of firings."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal

import numpy as np

from desk.store import Bar
from lab.block_trend import SupertrendDown, SupertrendUp
from lab.fast_bands import Params
from lab.fast_oscillators import _rsi_over
from lab.fast_parts import Fire, _ema, _under_ema
from lab.grid import MARGIN, Bools, Floats, Prices, _carried, _late, _sure, _wilder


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


def _stacked(p: Prices, params: Params) -> tuple[int, Bools]:
    """From the bar that seeds the slowest, whether the `a`-bar exponential average is over the
    `b`-bar one, and that over the `c`-bar one; and that first bar."""
    a, b, c = (int(params[k]) for k in "abc")
    first = max(a, b, c)
    upper = _gap(p, a, b)[first - max(a, b) :] > 0
    lower = _gap(p, b, c)[first - max(b, c) :] > 0
    return first - 1, upper & lower


def ema_stack(p: Prices, params: Params) -> Bools:
    """Whether the three averages are stacked `a` over `b` over `c`, bar by bar."""
    first, stacked = _stacked(p, params)
    return _late(first, stacked, len(p.close))


def ema_stack_broken(p: Prices, params: Params) -> Bools:
    """Whether the three averages, all seeded, are not stacked `a` over `b` over `c`."""
    first, stacked = _stacked(p, params)
    return _late(first, ~stacked, len(p.close))


def close_over_ema(p: Prices, params: Params) -> Bools:
    """Whether the close is over its `n`-bar exponential average, bar by bar."""
    n = int(params["n"])
    close, mean = p.close[n - 1 :], _ema(p.close, n)
    return _late(n - 1, _sure(p, close - mean, close + mean, np.inf) > 0, len(p.close))


def close_off_ema(p: Prices, params: Params) -> Bools:
    """Whether the close is more than `pct` per cent under its `n`-bar exponential average:
    100 times the average less the close, against `pct` times the average, both times `pct`'s
    denominator, so half per cents compare whole."""
    n, (top, bottom) = int(params["n"]), Decimal(params["pct"]).as_integer_ratio()
    close, mean = p.close[n - 1 :], _ema(p.close, n)
    left, right = 100 * bottom * (mean - close), top * mean
    return _late(n - 1, _sure(p, left - right, left + right, np.inf) > 0, len(p.close))


def close_reclaims_ema(p: Prices, params: Params) -> Bools:
    """Whether the close came back over its `fast`-bar exponential average, at or under it the
    bar before, while over its `n`-bar one, bar by bar."""
    fast = int(params["fast"])
    over = close_over_ema(p, {"n": fast})
    fired = np.zeros(len(p.close), dtype=np.bool_)
    fired[fast:] = over[fast:] & ~over[fast - 1 : -1]
    return fired & close_over_ema(p, {"n": params["n"]})


def _rsi_cross(p: Prices, params: Params, over: bool) -> Bools:
    """Whether Wilder's `n`-bar RSI crossed over `pct` (over: from at or under it the bar before)
    or back, bar by bar (`fast_oscillators`' own RSI over, sure of each side)."""
    n, above = int(params["n"]), _rsi_over(p, params)
    fired = np.zeros(len(p.close), dtype=np.bool_)
    fired[n + 1 :] = (above[n + 1 :] == over) & (above[n:-1] != over)
    return fired


def rsi_cross_over(p: Prices, params: Params) -> Bools:
    """Whether Wilder's `n`-bar RSI crossed over `pct`, from at or under it, bar by bar."""
    return _rsi_cross(p, params, over=True)


def rsi_cross_under(p: Prices, params: Params) -> Bools:
    """Whether Wilder's `n`-bar RSI fell to or under `pct`, from over it, bar by bar."""
    return _rsi_cross(p, params, over=False)


def rsi_at_or_under(p: Prices, params: Params) -> Bools:
    """Whether Wilder's `n`-bar RSI is seen and at or under `pct`, bar by bar."""
    return _late(int(params["n"]), ~_rsi_over(p, params)[int(params["n"]) :], len(p.close))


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


def _true_range(p: Prices) -> Floats:
    """Each bar's true range: its own high less its low, or further from the close before."""
    high, low, close = p.high, p.low, p.close
    spread = high - low
    gap = np.maximum(np.abs(high[1:] - close[:-1]), np.abs(low[1:] - close[:-1]))
    spread[1:] = np.maximum(spread[1:], gap)
    return spread


def close_over_keltner_atr(p: Prices, params: Params) -> Bools:
    """Whether the close is over its `n`-bar exponential average plus `mult` of Wilder's
    `atr`-bar average true range, bar by bar, from the bar that seeds both."""
    n, atr, mult = int(params["n"]), int(params["atr"]), float(params["mult"])
    first = max(n, atr) - 1
    band = (
        _ema(p.close, n)[first - n + 1 :] + mult * _wilder(_true_range(p), atr)[first - atr + 1 :]
    )
    close = p.close[first:]
    return _late(first, _sure(p, close - band, close + band, np.inf) > 0, len(p.close))


def _supertrend(p: Prices, params: Params) -> tuple[Bools, Bools]:
    """Whether each close from bar `n` is over the day before's upper band of Seban's Supertrend
    at `n` days and `mult` average true ranges, and under its lower, carried as the desk carries
    them (`lab.grid`'s rule at 10 and 3), each sign sure. A close too near a band to call is
    called by the blocks' own bands while the prices are whole, and refused (TooClose) if not."""
    n, mult = int(params["n"]), float(params["mult"])
    high, low, close = p.high, p.low, p.close
    width, middle = _wilder(_true_range(p), n), (high[n - 1 :] + low[n - 1 :]) / 2
    upper = _carried(middle + mult * width, close[n - 1 :])
    lower = -_carried(mult * width - middle, -close[n - 1 :])
    #: whether each band was carried (a close against its own day's), then each close against
    #: the day before's bands
    before, after, largest = close[n - 1 : -1], close[n:], p.largest[n:]
    sides = [(before - band[:-1], p.largest[n - 1 : -1]) for band in (upper, lower)]
    sides += [(after - band[:-1], largest) for band in (upper, lower)]
    if p.whole and any((np.abs(side) < MARGIN * size).any() for side, size in sides):
        return _exact_supertrend(p, n, Decimal(params["mult"]))
    over, under = (_sure(p, side, size, np.inf) for side, size in sides[2:])
    for side, size in sides[:2]:
        _sure(p, side, size, np.inf)
    total = len(close)
    return _late(n, over > 0, total), _late(n, under < 0, total)


def _exact_supertrend(p: Prices, n: int, mult: Decimal) -> tuple[Bools, Bools]:
    """The Supertrend blocks' own firings on whole prices: the desk's 28 digits, which a power
    of ten (the prices' last decimal place) leaves unchanged. The blocks read no day or volume."""
    up, down = SupertrendUp(n, mult), SupertrendDown(n, mult)
    columns = (p.high.tolist(), p.low.tolist(), p.close.tolist())
    fired: list[tuple[bool, bool]] = []
    for h, lo, c in zip(*columns, strict=True):
        close = Decimal(int(c))
        bar = Bar(date.min, close, Decimal(int(h)), Decimal(int(lo)), close, 0)
        fired.append((up.see(bar, False), down.see(bar, False)))
    over, under = np.array(fired, dtype=np.bool_).reshape(-1, 2).T
    return over, under


def supertrend_up(p: Prices, params: Params) -> Bools:
    """Whether the close is over the day before's upper Supertrend band, bar by bar."""
    return _supertrend(p, params)[0]


def supertrend_down(p: Prices, params: Params) -> Bools:
    """Whether the close is under the day before's lower Supertrend band, bar by bar."""
    return _supertrend(p, params)[1]


#: The family's firings by name, spread into `lab.fast.FIRES`.
TABLE: Mapping[str, Fire] = {
    "ema_cross_over": ema_cross_over,
    "ema_cross_under": ema_cross_under,
    "ema_stack": ema_stack,
    "ema_stack_broken": ema_stack_broken,
    "close_over_ema": close_over_ema,
    "close_off_ema": close_off_ema,
    "close_back_over_ema": close_over_ema,  #: the sell of his EMA_DISTANCE_REVERT
    "close_under_ema_stop": _under_ema,  #: the exit's close under its average, as a stop
    "close_reclaims_ema": close_reclaims_ema,
    "rsi_cross_over": rsi_cross_over,
    "rsi_cross_under": rsi_cross_under,
    "rsi_at_or_under": rsi_at_or_under,
    "macd_over_zero": ema_cross_over,  #: Appel's MACD line crosses zero as its averages cross
    "macd_under_zero": ema_cross_under,
    "adx_over": adx_over,
    "close_over_keltner_atr": close_over_keltner_atr,
    "supertrend_up": supertrend_up,
    "supertrend_down": supertrend_down,
}
