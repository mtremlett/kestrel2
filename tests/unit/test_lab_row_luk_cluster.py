"""RB-1151: QQQ bought back over three averages standing together, the shortest turning up."""

from __future__ import annotations

import math
from datetime import date
from decimal import Decimal

import numpy as np

from desk import venues
from desk.store import Bar
from lab import card_rows
from lab.block_own_luk_cluster import LUK_CLUSTER_BLOCKS
from lab.spec import Spec

NAME = "luk_ema_cluster"


def _bars(seed: int, count: int, drift: float = 0.0004) -> list[Bar]:
    """Made-up sessions: a random walk with its opens, highs and lows, the same every time."""
    rng = np.random.default_rng(seed)
    days = venues.sessions("US", date(2015, 1, 2), date(2024, 12, 31))[:count]
    close, out = 100.0, []
    for day in days:
        opened = close * (1 + rng.normal(0, 0.004))
        close = opened * (1 + rng.normal(drift, 0.013))
        high = max(opened, close) * (1 + abs(rng.normal(0, 0.005)))
        low = min(opened, close) * (1 - abs(rng.normal(0, 0.005)))
        o, h, lo, c = (Decimal(f"{price:.2f}") for price in (opened, high, low, close))
        out.append(Bar(day, o, h, lo, c, int(rng.integers(1000, 9000))))
    return out


def _ema(values: list[float], n: int) -> list[float]:
    """The exponential average, begun as the plain mean of its first n; not a number before."""
    out, value = [math.nan] * len(values), math.nan
    for at in range(n - 1, len(values)):
        step = 2 / (n + 1)
        value = sum(values[:n]) / n if at == n - 1 else value + step * (values[at] - value)
        out[at] = value
    return out


def _held(name: str, bars: list[Bar]) -> list[int]:
    """The days after whose close the row is in, the first being 0."""
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants) if want]


def _signals(bars: list[Bar]) -> list[int]:
    """The days whose close gives the buy."""
    close, high, low = ([float(getattr(b, k)) for b in bars] for k in ("close", "high", "low"))
    e = {n: _ema(close, n) for n in (9, 21, 50, 150)}
    out = list[int]()
    for n in range(149, len(bars)):
        three = [e[9][n], e[21][n], e[50][n]]
        reach = sum(high[n - 19 : n + 1]) / 20 - sum(low[n - 19 : n + 1]) / 20
        near = max(three) - min(three) <= reach
        turns = e[9][n] > e[9][n - 1] <= e[9][n - 2]
        back = low[n] < max(three) < close[n] and (close[n] - low[n]) / close[n] <= 0.05
        if near and turns and back and close[n] > e[150][n]:
            out.append(n)
    return out


def _reckoned(bars: list[Bar], signals: list[int]) -> list[int]:
    """The days held: in on a signal, out under the 9-day average or the signal day's low."""
    closes = [float(bar.close) for bar in bars]
    nine, wanted = _ema(closes, 9), set(signals)
    held, inside, floor = list[int](), False, 0.0
    for n, close in enumerate(closes):
        if inside:
            inside = close >= nine[n] and close >= floor
        elif n in wanted:
            inside, floor = True, float(bars[n].low)
        held += [n] if inside else []
    return held


def test_a_close_back_over_three_averages_standing_together_is_bought() -> None:
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    row, buys = card_rows.one(NAME), 0
    assert (row.lines, row.reads, row.fill) == (("QQQ",), ("QQQ",), "next_open")
    assert isinstance(row.rule, Spec)
    assert {row.rule.entry, row.rule.exit} == set(LUK_CLUSTER_BLOCKS), "not the page's parts"
    for seed in range(20):
        bars = _bars(seed, 700)
        want = _reckoned(bars, _signals(bars))
        assert _held(NAME, bars) == want, f"market {seed}"
        buys += sum(n - 1 not in want for n in want)
    assert buys >= 8, f"the markets try too few buys, {buys}"
