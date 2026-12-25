"""grid - THE FAST GRID ENGINE: each of the five strategies' position after every bar of a
line, worked out on whole arrays at once, for the ladder's many cells; kept only while a parity
test shows it holds what the desk (`desk/strategy.py`) holds after every bar (canon B2).

The desk works in exact decimals; this in floating point, so it never guesses. Prices become
whole numbers of the line's last decimal place, exact under 2**53; anything else is trusted only
by a wide margin, a closer comparison refused with `TooClose` for the desk's own engine. Each rule
says for every bar whether it would enter if out and stay if in; the position follows. His
exponential-average families answer the same, for many settings at once (settings by bars).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from desk import strategy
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


def _rsi2(p: Prices) -> tuple[Bools, Bools]:
    close, total = p.close, len(p.close)
    long, short = _windows(close, 200).sum(axis=1), _windows(close, 5).sum(axis=1)
    above = _sure(p, 200 * close[199:] - long, 200 * close[199:] + long) > 0
    stay = _sure(p, short - 5 * close[4:], short + 5 * close[4:]) >= 0
    gain, loss = (_wilder(np.maximum(sign * np.diff(close), 0), 2)[197:] for sign in (1, -1))
    low = loss > 0
    low[low] = _sure(p, (loss - 19 * gain)[low], p.largest[199:][low], np.inf) > 0
    return _late(199, above & low, total), _late(4, stay, total)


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
    enter, stay = _rule(name, p)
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
    kind, settings = STOP_BLOCKS[overlay]
    if kind == "atr_ratchet":
        return _ratcheted(_rule(name, p), p, settings)
    if kind not in ("fixed_stop", "support_trail"):
        raise TooClose(f"{kind} is walked only by the desk's own engine")
    top, base = (1 - Decimal(settings["pct"]) / 100).as_integer_ratio()
    trail, size = kind == "support_trail", int(settings.get("n", 1))
    floors = np.zeros(len(p.low))
    floors[size:] = _windows(p.low, size)[:-1].min(axis=1)  #: the lowest low of the bars before
    (enter, stay), out, holding, level, sides = _rule(name, p), [], False, 0.0, []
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
