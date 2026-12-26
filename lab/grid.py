"""grid - THE FAST GRID ENGINE: each of the five strategies' position after every bar of a
line, worked out on whole arrays at once, for the ladder's many cells; kept only while a parity
test shows it holds what the desk (`desk/strategy.py`) holds after every bar (canon B2).

The desk works in exact decimals; this in floating point, so it never guesses. Prices become
whole numbers of the line's last decimal place, exact under 2**53; anything else is trusted only
by a wide margin, a closer comparison refused with `TooClose` for the desk's own engine. Each rule
says for every bar whether it would enter if out and stay if in; the position follows. His
exponential-average and momentum families answer the same, for many settings at once (settings
by bars).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from desk import strategy
from desk.orders_parts import PLAIN_RATE
from desk.risk import TRADING_DAYS_A_YEAR
from desk.store import Bar
from lab.presets import STOP_BLOCKS, Overlay

Floats = NDArray[np.float64]
Bools = NDArray[np.bool_]

#: Floating point holds every whole number below this exactly.
EXACT = 2.0**53
#: The largest multiple of one price a sum here forms: the trend cross at its widest listed
#: setting adds 60 closes weighed 250 to 250 closes weighed 60, 2 * 60 * 250 in all.
LINEAR = 30000
#: A comparison is trusted when its sides differ by more than this part of its size.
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
    place: int  #: whole numbers of the last decimal place in one unit of the line's currency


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
    return Prices(
        table[0], table[1], table[2], whole, np.maximum.accumulate(table.max(axis=0)), place
    )


def _sure(p: Prices, margin: Floats, size: Floats, largest: Floats | float = 0.0) -> Floats:
    """The margin, once its sign is trusted everywhere: wide of its size, or worked out exactly."""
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


def _rsi2(
    p: Prices, length: int = 2, trend: int = 200, exit_length: int = 5, below: Decimal = Decimal(5)
) -> tuple[Bools, Bools]:
    close, total, cap = p.close, len(p.close), float(below)
    long, short = _windows(close, trend).sum(axis=1), _windows(close, exit_length).sum(axis=1)
    above = _sure(p, trend * close[trend - 1 :] - long, trend * close[trend - 1 :] + long) > 0
    last = exit_length * close[exit_length - 1 :]
    stay = _sure(p, short - last, short + last) >= 0
    first = trend - 1 - length  #: the Wilder values start at bar `length`
    gain, loss = (_wilder(np.maximum(sign * np.diff(close), 0), length)[first:] for sign in (1, -1))
    low = loss > 0
    gap = cap * loss - (100 - cap) * gain  #: positive when the RSI is under `below`
    low[low] = _sure(p, gap[low], cap * p.largest[trend - 1 :][low], np.inf) > 0
    return _late(trend - 1, above & low, total), _late(exit_length - 1, stay, total)


def _bollinger(p: Prices, length: int = 20, width: Decimal = Decimal(2)) -> tuple[Bools, Bools]:
    window = _windows(p.close, length)
    close, total = window[:, -1], window.sum(axis=1)
    under = total - length * close  #: `length` times how far the close is under the average
    stay = _sure(p, under, total + length * close) >= 0
    left = length * under * np.abs(under)
    right = float(Fraction(width) ** 2) * ((length * window - total[:, None]) ** 2).sum(axis=1)
    reach = np.sqrt(np.abs(left)) + np.sqrt(right)
    enter = _sure(p, left - right, total * reach, np.abs(left) + right) > 0
    return _late(length - 1, enter, len(p.close)), _late(length - 1, stay, len(p.close))


def _breakout(p: Prices, entry: int = 20, exit_length: int = 10) -> tuple[Bools, Bools]:
    top = _windows(p.high, entry).max(axis=1)[:-1]  #: the `entry` highs before each bar from it
    floor = _windows(p.low, exit_length).min(axis=1)[:-1]  #: the `exit_length` lows before each
    return _late(entry, p.close[entry:] > top, len(p.close)), _late(
        exit_length, p.close[exit_length:] >= floor, len(p.close)
    )


def _trend(p: Prices, fast: int = 50, slow: int = 200) -> tuple[Bools, Bools]:
    longer = _windows(p.close, slow).sum(axis=1)
    shorter = _windows(p.close, fast).sum(axis=1)[slow - fast :]
    margin = slow * shorter - fast * longer  #: positive when the fast average is the higher
    above = _sure(p, margin, slow * shorter + fast * longer) > 0
    crossed = above & ~np.r_[True, above[:-1]]  #: a cross before both averages existed is none
    return _late(slow - 1, crossed, len(p.close)), _late(slow - 1, above, len(p.close))


def _carried(band: Floats, close: Floats) -> Floats:
    """The upper band carried: no higher than the day before's while the close before was under."""
    out, closes = band.tolist(), close.tolist()
    for n in range(1, len(out)):
        if closes[n - 1] < out[n - 1]:
            out[n] = min(out[n], out[n - 1])
    return np.array(out)


def _supertrend(p: Prices, length: int = 10, multiple: Decimal = Decimal(3)) -> tuple[Bools, Bools]:
    high, low, close, total = p.high, p.low, p.close, len(p.close)
    first, times = length - 1, float(multiple)
    spread = high - low
    gap = np.maximum(np.abs(high[1:] - close[:-1]), np.abs(low[1:] - close[:-1]))
    spread[1:] = np.maximum(spread[1:], gap)
    width, middle = _wilder(spread, length), (high[first:] + low[first:]) / 2  #: both from `first`
    upper = _carried(middle + times * width, close[first:])
    lower = -_carried(times * width - middle, -close[first:])
    for band in (upper, lower):  #: whether each was carried, a close against its own day's
        _sure(p, close[first:-1] - band[:-1], p.largest[first:-1], np.inf)
    enter = _sure(p, close[length:] - upper[:-1], p.largest[length:], np.inf) > 0
    stay = _sure(p, close[length:] - lower[:-1], p.largest[length:], np.inf) >= 0
    return _late(length, enter, total), _late(length, stay, total)


#: The rules whose sweeps the fast engine answers at any listed setting, by the desk's name.
_SWEPT: Mapping[str, Callable[..., tuple[Bools, Bools]]] = {
    "rsi2_pullback": _rsi2,
    "bollinger_pullback": _bollinger,
    "breakout_20_10": _breakout,
    "trend_50_200": _trend,
    "supertrend_10_3": _supertrend,
}

#: The desk's five, by its names: for every bar, would it enter if out, would it stay if in.
RULES: Mapping[str, Callable[[Prices], tuple[Bools, Bools]]] = {
    "rsi2_pullback": _rsi2,
    "bollinger_pullback": _bollinger,
    "breakout_20_10": _breakout,
    "trend_50_200": _trend,
    "supertrend_10_3": _supertrend,
}


def _rule(name: str, p: Prices) -> tuple[Bools, Bools]:
    """The rule's enter and stay, by the desk's name: a published setting's, or the desk's listed
    neighbour of the breakout or the trend cross (`breakout_20_10[entry=15]`), its length read from
    `strategy.SWEEPS`. A name the desk does not list is refused by name."""
    if name in RULES:
        return RULES[name](p)
    base, _, rest = name.partition("[")
    key, _, text = rest.rstrip("]").partition("=")
    if name not in strategy.VARIANTS or base not in _SWEPT:
        raise KeyError(f"{name}: not a rule or a listed setting the fast engine answers")
    value = next(v for v in strategy.SWEEPS[base][key] if str(v) == text)
    return _SWEPT[base](p, **{key: value})


def held(name: str, p: Prices, overlay: Overlay = Overlay.NONE) -> Bools:
    """Whether the strategy is in the market after each bar, under his stop if one is given.
    Both enter and stay, or neither, settles it; only stay leaves it; only enter turns it over."""
    if overlay is not Overlay.NONE:
        return stopped(name, p, overlay)
    return _position(*_rule(name, p))


def _position(enter: Bools, stay: Bools) -> Bools:
    """Whether a rule's enter and stay leave it in the market after each bar."""
    turns = np.cumsum(enter & ~stay)
    settled = np.maximum.accumulate(np.where(enter == stay, np.arange(len(enter)), 0))
    was: Bools = enter[settled]  #: what the last settling bar left it
    turned: Bools = (turns - turns[settled]) % 2 == 1
    return was ^ turned


def trades(in_market: Bools) -> list[tuple[int, int | None]]:
    """The trades of a position after every bar: the bar each buy and each sale was decided on."""
    steps = np.diff(in_market.astype(np.int8), prepend=0)
    buys, sells = np.flatnonzero(steps == 1).tolist(), np.flatnonzero(steps == -1).tolist()
    return list(zip(buys, [*sells, *[None] * (len(buys) - len(sells))], strict=False))


def _ratcheted(rule: tuple[Bools, Bools], p: Prices, cfg: Mapping[str, int | Decimal]) -> Bools:
    """`held` under his ATR ratchet, in exact ten-thousandths of a last place: the ATR at the buy
    to four places, half up (a tie it cannot call is refused); none before it is known."""
    (enter, stay), size, k, step = rule, int(cfg["n"]), Fraction(cfg["k"]), Fraction(cfg["step"])
    if not p.whole:
        raise TooClose("prices too long for a range average to round exactly")
    gone = np.maximum(p.high[1:], p.close[:-1]) - np.minimum(p.low[1:], p.close[:-1])
    ticks, out = _wilder(gone, size) * 1e4 / p.place, []
    holding, above, stride, level = False, Fraction(0), Fraction(0), Fraction(-(10**99))
    for n, price in enumerate(p.close.tolist()):
        close = int(price) * 10**4
        if holding:
            if stride > 0 and close >= above:
                gain = (close - above) // stride + 1
                above, level = above + gain * stride, level + gain * stride
            holding = bool(stay[n]) and close > level
        elif holding := bool(enter[n]):
            level, stride = Fraction(-(10**99)), Fraction(0)
            if n >= size:
                tick = ticks[n - size]
                if abs(tick % 1 - 0.5) < MARGIN * tick:
                    raise TooClose("an ATR on the edge of its rounding")
                atr = int(tick + 0.5) * p.place
                level, above, stride = close - k * atr, close + step * atr, step * atr
        out.append(holding)
    return np.array(out, dtype=np.bool_)


def stopped(name: str, p: Prices, overlay: Overlay) -> Bools:
    """`held` under his stop, from its one home: out at a close at or under its level (the buying
    close, or the lowest low of his bars before, raised as it rises, less his per cent)."""
    return _stopped(_rule(name, p), p, overlay)


def _stopped(rule: tuple[Bools, Bools], p: Prices, overlay: Overlay) -> Bools:
    """A rule's enter and stay held under his stop."""
    kind, settings = STOP_BLOCKS[overlay]
    if kind == "atr_ratchet":
        return _ratcheted(rule, p, settings)
    if kind not in ("fixed_stop", "support_trail"):
        raise TooClose(f"{kind} is walked only by the desk's own engine")
    top, base = (1 - Decimal(settings["pct"]) / 100).as_integer_ratio()
    trail, size = kind == "support_trail", int(settings.get("n", 1))
    floors = np.zeros(len(p.low))
    floors[size:] = _windows(p.low, size)[:-1].min(axis=1)  #: the lowest low of the bars before
    (enter, stay), out, holding, level, sides = rule, [], False, 0.0, []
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


# His three exponential-average families (RB-824), many settings at once (rows) by every
# bar (columns), as the lab's rows `ema_cross`, `triple_ema_stack` and
# `price_vs_ema_vs_time` decide a bar at a time. An average is seeded, as the desk's is,
# with the plain mean of its first closes, so no bar before a setting's look-back trades.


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


# His three channel breakout families (`lab/catalogue.toml`): DONCHIAN_BREAKOUT,
# KELTNER_BREAKOUT and BB_SQUEEZE_BREAKOUT, each for a block of settings at once, as the
# lab's slow rule for the row holds (`lab.spec.SpecRule`). Their averages and bands are
# floating point, so a comparison is trusted only by the wide margin, else `TooClose`.

#: A setting of a channel family, in its catalogue row's order: see each family.
Setting = tuple[int | Decimal, ...]


def _side(p: Prices, line: Floats) -> Floats:
    """How far each close is over the line, its sign trusted; not a number where it is not."""
    return _sure(p, p.close - line, np.abs(p.close) + np.abs(line), np.inf)


def _true_range(p: Prices, days: int) -> Floats:
    """Wilder's `days`-bar average of the true range from its first full bar; before it, not a
    number."""
    high, low, close = p.high, p.low, p.close
    spread = high - low
    spread[1:] = np.maximum(spread[1:], np.abs(high[1:] - close[:-1]))
    spread[1:] = np.maximum(spread[1:], np.abs(low[1:] - close[:-1]))
    out = np.full(len(close), np.nan)
    out[days - 1 :] = _wilder(spread, days)
    return out


def _donchian(p: Prices, n_hi: int, n_lo: int, n: int) -> tuple[Bools, Bools]:
    """A close over the `n_hi` highs before, over its `n`-bar exponential average; out on a close
    under the `n_lo` lows before or under the average."""
    total, edge = len(p.close), _side(p, _averages(p.close, [n])[n])
    top = _windows(p.high, n_hi).max(axis=1)[:-1]
    floor = _windows(p.low, n_lo).min(axis=1)[:-1]
    enter = _late(n_hi, p.close[n_hi:] > top, total) & (edge > 0)
    leave = _late(n_lo, p.close[n_lo:] < floor, total) | (edge < 0)
    return enter, ~leave


def _keltner(p: Prices, n: int, days: int, mult: Decimal) -> tuple[Bools, Bools]:
    """A close over the `n`-bar exponential average plus `mult` of the `days`-bar average true
    range; out on a close under the average."""
    average = _averages(p.close, [n])[n]
    enter = _side(p, average + float(mult) * _true_range(p, days)) > 0
    return enter, ~(_side(p, average) < 0)


def _squeeze(p: Prices, n: int, look: int, k: Decimal) -> tuple[Bools, Bools]:
    """A close over the upper band, `k` deviations over the `n`-bar average, the bar after the
    band's width was the lowest of the last `look`, ties counted; out on a close under the
    average."""
    total, window = len(p.close), _windows(p.close, n)
    sums, dev = window.sum(axis=1), window.std(axis=1)
    width = _windows(4 * dev * n / sums, look)  #: from bar n + look - 2
    others = width[:, :-1].min(axis=1, initial=np.inf)
    squeezed = _sure(p, others - width[:, -1], width[:, -1], np.inf) >= 0
    close = p.close[n - 1 :]
    over = _sure(p, close - sums / n - float(k) * dev, close + sums / n, np.inf) > 0
    enter = _late(n + look - 1, squeezed[:-1] & over[look:], total)
    under = _sure(p, sums - n * close, sums + n * close) > 0
    return enter, ~_late(n - 1, under, total)


def _block(
    rule: Callable[..., tuple[Bools, Bools]], p: Prices, settings: Sequence[Setting]
) -> tuple[Bools, Bools]:
    """Each setting's enter and stay, a row each, a column a bar."""
    pairs = [rule(p, *(s if isinstance(s, Decimal) else int(s) for s in each)) for each in settings]
    shape = (len(settings), len(p.close))
    enter = np.array([e for e, _ in pairs], dtype=np.bool_).reshape(shape)
    return enter, np.array([s for _, s in pairs], dtype=np.bool_).reshape(shape)


def donchian_breakout(p: Prices, settings: Sequence[Setting]) -> tuple[Bools, Bools]:
    """DONCHIAN_BREAKOUT at each setting (n_hi, n_lo, the average's length)."""
    return _block(_donchian, p, settings)


def keltner_breakout(p: Prices, settings: Sequence[Setting]) -> tuple[Bools, Bools]:
    """KELTNER_BREAKOUT at each setting (the average's length, true range days, mult)."""
    return _block(_keltner, p, settings)


def bb_squeeze_breakout(p: Prices, settings: Sequence[Setting]) -> tuple[Bools, Bools]:
    """BB_SQUEEZE_BREAKOUT at each setting (the band's length, look, k deviations)."""
    return _block(_squeeze, p, settings)


# His MACD, CCI and RSI trend families (RB-825, RB-826), many settings at once by every bar,
# as the lab's rows `macd_zero_cross`, `cci_trend`, `cci_mean_revert` and `rsi_trend_50`
# decide a bar at a time: no bar before a setting's longest look-back trades.


def _rows(values: Sequence[Bools], total: int) -> Bools:
    """One row of every bar for each setting, in the settings' order."""
    return np.array(values, dtype=np.bool_).reshape(len(values), total)


def _trends(p: Prices, lengths: Sequence[int]) -> dict[int, Floats]:
    """How far each close is over each length's exponential average, NaN until it is seeded."""
    return {n: _gap(p.close, ema) for n, ema in _averages(p.close, lengths).items()}


def _cci(p: Prices, n: int, level: int, over: bool) -> Bools:
    """Whether Lambert's `n`-bar CCI is over `level` (`over`) or under minus `level` after each
    bar, compared on whole sums as the lab's block is: false before its window fills and on a
    window with no deviation."""
    window = _windows(p.high + p.low + p.close, n)
    total = window.sum(axis=1)
    gap = (n * window[:, -1] - total) * (1 if over else -1)
    spread = np.abs(n * window - total[:, None]).sum(axis=1)
    left, right = 200 * n * gap, 3 * level * spread
    size = np.abs(left) + right
    beyond = _sure(p, left - right, size, size) > 0
    return _late(n - 1, beyond, len(p.close))


def _rsi_over_half(p: Prices, n: int) -> tuple[Bools, Bools]:
    """Whether Wilder's `n`-bar RSI is over 50 after each bar (100 while nothing has been lost),
    and whether it is read yet: gains over losses, as their smoothed difference is over nothing."""
    change, total = np.diff(p.close), len(p.close)
    if len(change) < n:
        return np.zeros(total, dtype=np.bool_), np.zeros(total, dtype=np.bool_)
    net = _wilder(change, n)  #: the smoothed gain less the smoothed loss, from bar n
    size = _wilder(np.maximum(change, 0), n) + _wilder(np.maximum(-change, 0), n)
    seed = p.whole and float(change[:n].sum()) == 0
    flat = np.logical_and.accumulate(np.r_[seed, change[n:] == 0])  #: exactly even
    if (~flat & (np.abs(net) < MARGIN * size)).any():
        raise TooClose("an RSI too close to 50 for floating point to call")
    unlost = np.logical_and.accumulate(change >= 0)[n - 1 :]
    over = unlost | (~flat & (net > 0))
    return _late(n, over, total), _late(n, np.ones(len(net), dtype=np.bool_), total)


def macd_zero_cross(p: Prices, settings: Sequence[tuple[int, ...]]) -> tuple[Bools, Bools]:
    """Enter as the MACD line (the `fast` average less the `slow`) crosses over zero with the
    close over its `trend` average; stay until the line crosses under zero."""
    enter, stay = ema_cross(p, [(fast, slow) for fast, slow, _ in settings])
    trends = _trends(p, [trend for *_, trend in settings])
    over = _rows([trends[trend] > 0 for *_, trend in settings], len(p.close))
    return enter & over, stay


def cci_trend(p: Prices, settings: Sequence[tuple[int, ...]]) -> tuple[Bools, Bools]:
    """Enter as the `n`-bar CCI crosses over `level`, read and not over it the bar before, with
    the close over its `average`; stay until a close under that average."""
    trends, enter, stay = _trends(p, [average for *_, average in settings]), [], []
    for n, level, average in settings:
        over = _cci(p, n, level, over=True)
        crossed = over & ~np.r_[True, over[:-1]]
        crossed[:n] = False  #: the bar before was not yet read
        enter.append(crossed & (trends[average] > 0))
        stay.append(~(trends[average] < 0))
    return _rows(enter, len(p.close)), _rows(stay, len(p.close))


def cci_mean_revert(p: Prices, settings: Sequence[tuple[int, ...]]) -> tuple[Bools, Bools]:
    """Enter while the `n`-bar CCI is under minus `buy`; stay until it is over `sell`."""
    enter = [_cci(p, n, buy, over=False) for n, buy, _ in settings]
    leave = [_cci(p, n, sell, over=True) for n, _, sell in settings]
    return _rows(enter, len(p.close)), ~_rows(leave, len(p.close))


def rsi_trend_50(p: Prices, settings: Sequence[tuple[int, ...]]) -> tuple[Bools, Bools]:
    """Enter as the `n`-bar RSI crosses over 50 from at or under it, with the close over its
    `average`; stay until it falls back to 50 or under from over it."""
    trends, enter, stay = _trends(p, [average for _, average in settings]), [], []
    for n, average in settings:
        over, read = _rsi_over_half(p, n)
        both = read & np.r_[False, read[:-1]]  #: read on this bar and the one before
        before = np.r_[False, over[:-1]]
        enter.append(both & ~before & over & (trends[average] > 0))
        stay.append(~(both & before & ~over))
    return _rows(enter, len(p.close)), _rows(stay, len(p.close))


def ema_distance_revert(p: Prices, settings: Sequence[tuple[int, Decimal]]) -> tuple[Bools, Bools]:
    """His EMA-distance mean reversion (RB-826), as the lab's row `ema_distance_revert`: enter on
    a close more than `pct` per cent under its `n` average; stay until a close back over it."""
    ema = _averages(p.close, [n for n, _ in settings])
    under = [_gap(ema[n] * float(1 - pct / 100), p.close) > 0 for n, pct in settings]
    over = [_gap(p.close, ema[n]) > 0 for n, _ in settings]
    return _rows(under, len(p.close)), ~_rows(over, len(p.close))


def _near(p: Prices, ranges: tuple[Floats, Floats], pct: int, from_top: bool) -> Bools:
    """Whether each close lies within `pct` per cent of its window's range, from the top or the
    bottom: false before the window fills and where the range is flat."""
    top, bottom = ranges
    close = p.close[len(p.close) - len(top) :]
    gap = top - close if from_top else close - bottom
    left, right = 100 * gap, pct * (top - bottom)
    size = np.abs(left) + right
    ranged = top > bottom
    margin = np.zeros(len(top))
    margin[ranged] = _sure(p, (right - left)[ranged], size[ranged], size[ranged])
    return _late(len(p.close) - len(top), ranged & (margin >= 0), len(p.close))


def williams_r(p: Prices, settings: Sequence[tuple[int, ...]]) -> tuple[Bools, Bools]:
    """His Williams %R mean reversion (RB-825), as the lab's `close_near_range_low` and `_high`:
    buy while the close is within `low` per cent of the `n`-bar range from its bottom (his minus
    90 is 10); stay until it is within `high` per cent of it from its top."""
    ranges = {
        n: (_windows(p.high, n).max(axis=1), _windows(p.low, n).min(axis=1))
        for n in {n for n, *_ in settings}
    }
    enter = [_near(p, ranges[n], low, from_top=False) for n, low, _ in settings]
    leave = [_near(p, ranges[n], high, from_top=True) for n, _, high in settings]
    return _rows(enter, len(p.close)), ~_rows(leave, len(p.close))


# One command searches a whole family of settings over one line (RB-823), each setting under
# each of his three stops, bought and sold at the next bar's open after costs, every setting's
# rows kept in a file as it goes, so a stopped search carries on where it was.

Rule = Callable[[Prices, Sequence[tuple[int, ...]]], tuple[Bools, Bools]]
#: Each family by name: its rule and every setting of its range (EMA cross: fast below slow).
FAMILIES: Mapping[str, tuple[Rule, tuple[tuple[int, ...], ...]]] = {
    "ema_cross": (ema_cross, tuple(combinations(range(5, 202), 2))),
}
LEG = 2 * PLAIN_RATE  #: a leg's half spread and slippage, a plain London fund's (`assumed`)
Trade = tuple[int, int | None, Decimal, Decimal | None]  #: bought, sold, paid, got: bars' opens


@dataclass(frozen=True)
class Row:
    """One setting under one stop over the line: what a pound became, less one, after costs,
    that a year, the worst fall from a high, and the yearly Sharpe (None: no day moved). A trade
    still open at the line's end is listed, never counted: how it ends is not known."""

    setting: tuple[int, ...]
    stop: str
    trades: tuple[Trade, ...]
    gain: float
    yearly: float
    fall: float
    sharpe: float | None


class Searched(NamedTuple):
    """Every row the file holds, the settings and stops the fast engine refused with why, and
    how many were tried: both together."""

    rows: tuple[Row, ...]
    refused: tuple[tuple[tuple[int, ...], str, str], ...]
    tried: int


def _row(bars: Sequence[Bar], setting: tuple[int, ...], stop: Overlay, held: Bools) -> Row:
    """The row of a position after every bar, each decision traded at the next bar's open."""
    end, opens = len(bars) - 1, [float(b.open) for b in bars]
    made = [(b + 1, None if s is None or s >= end else s + 1) for b, s in trades(held) if b < end]
    closes, moves = np.array([float(b.close) for b in bars]), np.zeros(len(bars))
    for b, s in made:
        if s is not None:
            moves[b] = closes[b] / opens[b] * (1 - float(LEG)) - 1
            moves[b + 1 : s] = closes[b + 1 : s] / closes[b : s - 1] - 1
            moves[s] = opens[s] / closes[s - 1] * (1 - float(LEG)) - 1
    curve = np.cumprod(1 + moves)
    spread, years = float(moves.std()), (bars[-1].day - bars[0].day).days / 365.25
    return Row(
        setting,
        stop.value,
        tuple((b, s, bars[b].open, None if s is None else bars[s].open) for b, s in made),
        float(curve[-1] - 1),
        float(curve[-1] ** (1 / years) - 1),
        float((1 - curve / np.maximum.accumulate(np.r_[1.0, curve])[1:]).max()),
        float(moves.mean() / spread * TRADING_DAYS_A_YEAR**0.5) if spread else None,
    )


def _tried(
    rule: Rule, bars: Sequence[Bar], p: Prices, setting: tuple[int, ...]
) -> tuple[list[Row], list[tuple[str, str]]]:
    """One setting's rows under each of his stops, and the stops floating point refused."""
    try:
        enter, stay = rule(p, [setting])
    except TooClose as why:
        return [], [(stop.value, str(why)) for stop in STOP_BLOCKS]
    rows, refused = [], []
    for stop in STOP_BLOCKS:
        try:
            held = _stopped((enter[0], stay[0]), p, stop)
        except TooClose as why:
            refused.append((stop.value, str(why)))
        else:
            rows.append(_row(bars, setting, stop, held))
    return rows, refused


def _written(row: Row) -> dict[str, Any]:
    """A row as a line of the file holds it, every price as its exact text."""
    made = [(b, s, str(paid), None if got is None else str(got)) for b, s, paid, got in row.trades]
    return {**row.__dict__, "trades": made}


def _read(line: Mapping[str, Any]) -> Row:
    """A row back from its line of the file, exactly as it was kept."""
    trades = tuple(
        (b, s, Decimal(paid), None if got is None else Decimal(got))
        for b, s, paid, got in line["trades"]
    )
    return Row(**{**line, "setting": tuple(line["setting"]), "trades": trades})


def search(
    family: str,
    bars: Sequence[Bar],
    settings: Sequence[tuple[int, ...]],
    file: Path,
    most: int | None = None,
) -> Searched:
    """Every setting of `settings` not yet in `file`, at most `most` more of them, tried under
    each of his stops and kept there a line a setting; a file of another family or other bars
    is refused by name, and so is a bar of the sealed last year, at any timeframe."""
    from lab import history_bars  #: it reads the cell, which reads this engine

    if len(bars) < 2 or bars[-1].day <= bars[0].day:
        raise ValueError(f"{len(bars)} bars on one day or none: no year to search over")
    if any(bar.day > history_bars.SEALED_TO for bar in bars):
        raise ValueError(f"a bar after {history_bars.SEALED_TO}: the last year is sealed")
    key = {"family": family, "bars": hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}
    if not file.is_file():
        file.write_text(json.dumps(key) + "\n", encoding="utf-8")
    with file.open(encoding="utf-8") as lines:
        head, *kept = [json.loads(line) for line in lines]
    if head != key:
        raise ValueError(f"{file}: kept for {head['family']} on other bars, not {family} on these")
    done, rule, p = {tuple(line["setting"]) for line in kept}, FAMILIES[family][0], prices(bars)
    with file.open("a", encoding="utf-8") as out:
        for setting in [s for s in settings if tuple(s) not in done][:most]:
            made, refused = _tried(rule, bars, p, tuple(setting))
            line = {"setting": setting, "rows": [_written(r) for r in made], "refused": refused}
            out.write(json.dumps(line) + "\n")
            kept.append(json.loads(json.dumps(line)))
    rows = tuple(_read(row) for line in kept for row in line["rows"])
    told = tuple((tuple(k["setting"]), stop, why) for k in kept for stop, why in k["refused"])
    return Searched(rows, told, len(rows) + len(told))


def main(argv: Sequence[str], home: Path) -> None:
    """`python -m lab.grid <family> <symbol> <file>`: the family over one line's sealed daily
    bars, carried on in the file a hundred settings at a time, saying settings a second."""
    from lab import history_bars, market  #: they read the cell, which reads this engine

    family, symbol, file = argv
    bars = history_bars.reader(home, sealed=True)(market.line_for(symbol))
    settings, began = FAMILIES[family][1], time.monotonic()
    total, made = len(settings) * len(STOP_BLOCKS), search(family, bars, settings, Path(file), 0)
    first = made.tried
    while made.tried < total:
        made = search(family, bars, settings, Path(file), 100)
        pace = (made.tried - first) / len(STOP_BLOCKS) / (time.monotonic() - began)
        said = (
            f"{made.tried} of {total} ({len(made.refused)} refused), {pace:.1f} settings a second"
        )
        sys.stdout.write(f"{family} {symbol}: {said}\n")


if __name__ == "__main__":
    main(sys.argv[1:], Path(os.environ["KESTREL2_DATA"]))
