"""grid - THE FAST GRID ENGINE: each of the five strategies' position after every bar of a
line, worked out on whole arrays at once, for the ladder's many cells; kept only while a parity
test shows it holds what the desk (`desk/strategy.py`) holds after every bar (canon B2).

The desk works in exact decimals; this in floating point, so it never guesses. Prices become
whole numbers of the line's last decimal place, whose sums are exact under 2**53, where a tie
is a true tie. Anything else is trusted only when its two sides differ by a wide margin of the
prices behind them; a closer comparison is refused with `TooClose`, for the desk's own engine.

Each rule says for every bar whether it would enter if out and stay if in; none of the five's
indicators depends on its position, so both are worked out at once and the position follows.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from desk.store import Bar
from lab.presets import STOP_BLOCKS, Overlay

Floats = NDArray[np.float64]
Bools = NDArray[np.bool_]

#: Floating point holds every whole number below this exactly.
EXACT = 2.0**53
#: The largest multiple of one price a sum here forms: 200 closes and 200 times a close.
LINEAR = 400
#: A comparison of rounded numbers is trusted when its sides differ by more than this part
#: of its size, which is never less than the prices it was worked out from: rounding moves
#: a result by about one part in 10**13 of those at the very most.
MARGIN = 1e-9
#: The desk keeps 28 digits. Its sums of a line's prices are exact below this.
DESK = 10**28


class TooClose(Exception):
    """Floating point cannot call it: the desk's own engine must decide."""


@dataclass(frozen=True)
class Prices:
    """A line's bars as arrays, oldest first, in whole numbers of its last decimal place."""

    high: Floats
    low: Floats
    close: Floats
    whole: bool  #: every price, and every sum of them a rule forms, is held exactly
    largest: Floats  #: the largest price of each bar and of every bar before it


def prices(bars: Sequence[Bar]) -> Prices:
    """The bars' highs, lows and closes as arrays, each price told apart from every other."""
    ratios = [
        [value.as_integer_ratio() for value in column]
        for column in ([b.high for b in bars], [b.low for b in bars], [b.close for b in bars])
    ]
    step = math.lcm(*(bottom for column in ratios for _, bottom in column))
    place = next(10**n for n in range(step.bit_length() + 1) if 10**n % step == 0)
    steps = [[top * (place // bottom) for top, bottom in column] for column in ratios]
    distinct = {number for column in steps for number in column}
    if max(distinct, default=0) * 200 >= DESK:
        raise TooClose("prices too long for the desk's own sums to be exact")
    table = np.array(steps, dtype=np.float64).reshape(3, len(bars))
    if len(distinct) != len(set(table.ravel().tolist())):
        raise TooClose("two prices too close for floating point to tell apart")
    whole = max(distinct, default=0) * LINEAR < EXACT
    return Prices(table[0], table[1], table[2], whole, np.maximum.accumulate(table.max(axis=0)))


def _sure(p: Prices, margin: Floats, size: Floats, largest: Floats | float = 0.0) -> Floats:
    """The margin, once its sign can be trusted everywhere: it is clear of nothing by a
    wide margin of its size, or it is a whole number worked out exactly (the prices are
    whole and `largest`, the largest number the comparison formed, is under 2**53)."""
    doubt = np.abs(margin) < MARGIN * size
    if p.whole:
        doubt &= np.asarray(largest) >= EXACT
    if doubt.any():
        raise TooClose("a comparison too close for floating point to call")
    return margin


def _windows(values: Floats, size: int) -> Floats:
    """Row n holds the `size` values that end at bar n + size - 1."""
    if len(values) < size:
        return np.empty((0, size))
    return sliding_window_view(values, size)


def _late(first: int, values: Bools, total: int) -> Bools:
    """The values, which start at bar `first`, over all the bars: false before them."""
    out = np.zeros(total, dtype=np.bool_)
    out[first:] = values
    return out


def _wilder(values: Floats, size: int) -> Floats:
    """Wilder's smoothing, from the bar that completes its first `size` values on."""
    if len(values) < size:
        return np.empty(0)
    out = [float(values[:size].sum()) / size]
    for value in values[size:].tolist():
        out.append((out[-1] * (size - 1) + value) / size)
    return np.array(out)


def _rsi2(p: Prices) -> tuple[Bools, Bools]:
    close, total = p.close, len(p.close)
    long, short = _windows(close, 200).sum(axis=1), _windows(close, 5).sum(axis=1)
    above = _sure(p, 200 * close[199:] - long, 200 * close[199:] + long) > 0
    stay = _sure(p, short - 5 * close[4:], short + 5 * close[4:]) >= 0
    change = np.diff(close)
    #: both start at bar 2; from bar 199 on is all a buy can read
    gain, loss = (_wilder(np.maximum(sign * change, 0), 2)[197:] for sign in (1, -1))
    #: an RSI under 5 is a loss over 19 times the gain; with no loss at all it is 100. A
    #: change is a close less a close, so it is only as sure as the closes so far are
    low = loss > 0
    low[low] = _sure(p, (loss - 19 * gain)[low], p.largest[199:][low], np.inf) > 0
    return _late(199, above & low, total), _late(4, stay, total)


def _bollinger(p: Prices) -> tuple[Bools, Bools]:
    window = _windows(p.close, 20)
    close, total = window[:, -1], window.sum(axis=1)
    under = total - 20 * close  #: 20 times how far the close is under the average
    stay = _sure(p, under, total + 20 * close) >= 0
    #: under the lower band: 20 x under squared exceeds 4 x the squares about the average
    left = 20 * under * np.abs(under)
    right = 4 * ((20 * window - total[:, None]) ** 2).sum(axis=1)
    reach = np.sqrt(np.abs(left)) + np.sqrt(right)
    enter = _sure(p, left - right, total * reach, np.abs(left) + right) > 0
    return _late(19, enter, len(p.close)), _late(19, stay, len(p.close))


def _breakout(p: Prices) -> tuple[Bools, Bools]:
    #: a price against a price is exact: `prices` told every one apart
    top = _windows(p.high, 20).max(axis=1)[:-1]  #: the 20 highs before each bar from 20
    floor = _windows(p.low, 10).min(axis=1)[:-1]  #: the 10 lows before each bar from 10
    total = len(p.close)
    return _late(20, p.close[20:] > top, total), _late(10, p.close[10:] >= floor, total)


def _trend(p: Prices) -> tuple[Bools, Bools]:
    slow = _windows(p.close, 200).sum(axis=1)
    fast = _windows(p.close, 50).sum(axis=1)[150:]
    above = _sure(p, 4 * fast - slow, 4 * fast + slow) > 0
    crossed = above & ~np.r_[True, above[:-1]]  #: a cross before both averages existed is none
    return _late(199, crossed, len(p.close)), _late(199, above, len(p.close))


def _carried(band: Floats, close: Floats) -> Floats:
    """The upper band carried: no higher than the day before's while the close before was under."""
    out, closes = band.tolist(), close.tolist()
    for n in range(1, len(out)):
        if closes[n - 1] < out[n - 1]:
            out[n] = min(out[n], out[n - 1])
    return np.array(out)


def _supertrend(p: Prices) -> tuple[Bools, Bools]:
    high, low, close, total = p.high, p.low, p.close, len(p.close)
    spread = high - low
    gap = np.maximum(np.abs(high[1:] - close[:-1]), np.abs(low[1:] - close[:-1]))
    spread[1:] = np.maximum(spread[1:], gap)
    width, middle = _wilder(spread, 10), (high[9:] + low[9:]) / 2  #: both from bar 9
    upper = _carried(middle + 3 * width, close[9:])
    lower = -_carried(3 * width - middle, -close[9:])
    #: a band is a middle less a width, so it is only as sure as the prices so far are
    for band in (upper, lower):  #: whether each was carried, a close against its own day's
        _sure(p, close[9:-1] - band[:-1], p.largest[9:-1], np.inf)
    after = close[10:]  #: each close against the bands of the day before
    enter = _sure(p, after - upper[:-1], p.largest[10:], np.inf) > 0
    stay = _sure(p, after - lower[:-1], p.largest[10:], np.inf) >= 0
    return _late(10, enter, total), _late(10, stay, total)


#: The desk's five, by its names: for every bar, would it enter if out, would it stay if in.
RULES: Mapping[str, Callable[[Prices], tuple[Bools, Bools]]] = {
    "rsi2_pullback": _rsi2,
    "bollinger_pullback": _bollinger,
    "breakout_20_10": _breakout,
    "trend_50_200": _trend,
    "supertrend_10_3": _supertrend,
}


def held(name: str, p: Prices) -> Bools:
    """Whether the strategy is in the market after each bar. It starts out. A bar on which
    it would both enter and stay, or neither, settles it whatever it held; one on which it
    would only stay leaves it as it was; one on which it would only enter turns it over.
    The first bar settles it out: no rule enters or stays before its indicators are full."""
    enter, stay = RULES[name](p)
    turns = np.cumsum(enter & ~stay)
    settled = np.maximum.accumulate(np.where(enter == stay, np.arange(len(enter)), 0))
    was: Bools = enter[settled]  #: what the last settling bar left it
    turned: Bools = (turns - turns[settled]) % 2 == 1
    return was ^ turned


def stopped(name: str, p: Prices, overlay: Overlay) -> Bools:
    """`held` under his stop, from its one home: out at a close at or under its level (the buying
    close, or the lowest low of his bars before, raised as it rises, less his per cent)."""
    kind, settings = STOP_BLOCKS[overlay]
    if kind not in ("fixed_stop", "support_trail"):
        raise TooClose(f"{kind} is walked only by the desk's own engine")
    top, base = (1 - Decimal(settings["pct"]) / 100).as_integer_ratio()
    trail, size = kind == "support_trail", int(settings.get("n", 1))
    floors = np.zeros(len(p.low))
    floors[size:] = _windows(p.low, size)[:-1].min(axis=1)  #: the lowest low of the bars before
    (enter, stay), out, holding, level, sides = RULES[name](p), [], False, 0.0, []
    for n, close in enumerate(p.close.tolist()):
        if not holding:
            holding, level = bool(enter[n]), 0.0 if trail else close
        elif holding := bool(stay[n]):
            level = max(level, floors[n]) if trail else level
            sides.append((base * close - top * level, base * close + top * level))
            holding = sides[-1][0] > 0
        out.append(holding)
    _sure(p, (m := np.array(sides).reshape(-1, 2))[:, 0], m[:, 1], base * p.largest.max(initial=0))
    return np.array(out, dtype=np.bool_)
