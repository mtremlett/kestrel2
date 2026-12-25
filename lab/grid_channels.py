"""grid_channels - the fast engine's three channel breakout families, his DONCHIAN_BREAKOUT,
KELTNER_BREAKOUT and BB_SQUEEZE_BREAKOUT (`lab/catalogue.toml`), each for a whole block of
settings at once: a row a setting, a column a bar, whether it would enter if out and whether it
stays if in, as the lab's own slow rule for the row holds (`lab.spec.SpecRule`). Averages here
are floating point, so a comparison is trusted only by `grid`'s wide margin, else `TooClose`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import Decimal

import numpy as np

from lab.grid import Bools, Floats, Prices, _late, _sure, _wilder, _windows

#: A setting of a family, in its catalogue row's order: see each family.
Setting = tuple[int | Decimal, ...]


def _ema(values: Floats, n: int) -> Floats:
    """The exponential average, seeded with the plain average of the first `n` values as the
    desk's is; not a number before that bar."""
    out = np.full(len(values), np.nan)
    if len(values) < n:
        return out
    value = float(values[:n].sum()) / n
    out[n - 1] = value
    for i, close in enumerate(values[n:].tolist(), n):
        value += (close - value) * 2 / (n + 1)
        out[i] = value
    return out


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
    total, edge = len(p.close), _side(p, _ema(p.close, n))
    top = _windows(p.high, n_hi).max(axis=1)[:-1]
    floor = _windows(p.low, n_lo).min(axis=1)[:-1]
    enter = _late(n_hi, p.close[n_hi:] > top, total) & (edge > 0)
    leave = _late(n_lo, p.close[n_lo:] < floor, total) | (edge < 0)
    return enter, ~leave


def _keltner(p: Prices, n: int, days: int, mult: Decimal) -> tuple[Bools, Bools]:
    """A close over the `n`-bar exponential average plus `mult` of the `days`-bar average true
    range; out on a close under the average."""
    average = _ema(p.close, n)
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
