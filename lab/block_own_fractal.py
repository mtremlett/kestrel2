"""block_own_fractal - our form of the fractal adaptive bands page (g1353). Over the last `n`
bars, today's in, N1 and N2 are the highest high less the lowest low of the newer and the older
half, each over the half's length, and N3 that of all `n` over `n`. D is ln((N1 + N2) / N3) / ln 2,
or 1 when any is nothing; alpha is exp(-4.5 (D - 1)), kept from 0.01 to 1. The average starts at
the `n`th bar's midpoint of high and low, then moves by alpha of its distance to today's. A band
is `tenths` tenths of the plain mean of the last `n` true ranges, each needing the close before,
so both parts are silent till bar n + 1. Floats, for the logarithm the page takes."""

from __future__ import annotations

from collections import deque
from functools import partial
from math import exp, log

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot

_SLOWEST, _CURVE = 0.01, -4.6  #: the page's least alpha and its curve on D


def _alpha(highs: list[float], lows: list[float]) -> float:
    """The page's alpha over these bars, oldest first, from their fractal dimension D."""
    half = len(highs) // 2

    def spread(at: slice) -> float:
        return (max(highs[at]) - min(lows[at])) / len(highs[at])

    n1, n2, n3 = spread(slice(half, None)), spread(slice(None, half)), spread(slice(None))
    d = log((n1 + n2) / n3) / log(2) if min(n1, n2, n3) > 0 else 1.0
    return min(max(exp(_CURVE * (d - 1)), _SLOWEST), 1.0)


class FractalBand(Block):
    """Fires on a close over the adaptive average by `tenths` tenths of the mean true range, or
    (`sell`) on one under it by that many."""

    def __init__(self, n: int, tenths: int, sell: bool = False) -> None:
        self._highs: deque[float] = deque(maxlen=n)
        self._lows: deque[float] = deque(maxlen=n)
        self._ranges: deque[float] = deque(maxlen=n)
        self._width, self._sell = tenths / 10, sell
        self._mean: float | None = None  #: the adaptive average, from the `n`th bar
        self._last: float | None = None  #: the close before, for the true range

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        high, low, close = float(bar.high), float(bar.low), float(bar.close)
        self._highs.append(high)
        self._lows.append(low)
        if self._last is not None:
            self._ranges.append(max(high, self._last) - min(low, self._last))
        self._last, mid = close, (high + low) / 2
        if self._mean is not None:
            self._mean += _alpha(list(self._highs), list(self._lows)) * (mid - self._mean)
        elif len(self._highs) == self._highs.maxlen:
            self._mean = mid
        if self._mean is None or len(self._ranges) < (self._ranges.maxlen or 0):
            return False
        band = self._width * sum(self._ranges) / len(self._ranges)
        return close < self._mean - band if self._sell else close > self._mean + band


_N_TENTHS = {"n": DAYS_RANGE, "tenths": Param(int, 1, 100)}
FRACTAL_BLOCKS = {
    "close_over_fractal_band": Spot(Kind.ENTRY, FractalBand, _N_TENTHS),
    "close_under_fractal_band": Spot(Kind.EXIT, partial(FractalBand, sell=True), _N_TENTHS),
}
