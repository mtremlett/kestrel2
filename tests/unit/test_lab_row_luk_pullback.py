"""RB-1151: QQQ's dips under a short average, closed back over it in a rising stack (after Luk)."""

from __future__ import annotations

import math
import random
from datetime import date
from decimal import Decimal

from desk import venues
from desk.store import Bar
from lab import card_rows
from lab.block_own_luk_pullback import LUK_PULLBACK_BLOCKS

ROWS = {"luk_pullback_9ema": 9, "luk_pullback_21ema": 21}  #: each row and the average it leans on


def _bars(seed: int) -> list[Bar]:
    """700 made-up sessions: a rising random walk with its highs and lows, the same every time."""
    rng = random.Random(seed)  # noqa: S311 - made-up prices, not a secret
    days = venues.sessions("US", date(2015, 1, 2), date(2024, 12, 31))[:700]
    close, out = 100.0, []
    for day in days:
        opened = close * (1 + rng.gauss(0, 0.004))
        close = opened * (1 + rng.gauss(0.001, 0.013))
        high = max(opened, close) * (1 + abs(rng.gauss(0, 0.005)))
        low = min(opened, close) * (1 - abs(rng.gauss(0, 0.005)))
        o, h, lo, c = (Decimal(f"{price:.2f}") for price in (opened, high, low, close))
        out.append(Bar(day, o, h, lo, c, rng.randrange(1000, 9000)))
    return out


def _ema(values: list[float], n: int) -> list[float]:
    """The exponential average, begun as the plain mean of its first n; not a number before."""
    out, value = [math.nan] * len(values), math.nan
    for at in range(n - 1, len(values)):
        step = 2 / (n + 1)
        value = sum(values[:n]) / n if at == n - 1 else value + step * (values[at] - value)
        out[at] = value
    return out


def _signals(bars: list[Bar], lean: int) -> list[int]:
    """The days whose close gives the buy."""
    close, high, low = ([float(getattr(b, k)) for b in bars] for k in ("close", "high", "low"))
    e = {n: _ema(close, n) for n in (9, 21, 50, 150)}
    out, dipped = list[int](), True  #: a low under the 21-day since the high; no high seen yet
    for n in range(len(bars)):
        fresh = n >= 19 and high[n] > max(high[n - 19 : n])
        stack = e[9][n] > e[21][n] > e[50][n] and e[9][n] > e[9][n - 1]
        leads = close[n] > e[50][n] and close[n] > e[150][n]
        back = low[n] < e[lean][n] < close[n] and (close[n] - low[n]) / close[n] <= 0.05
        if stack and leads and back and (lean == 9 or not (dipped or fresh)):
            out.append(n)
        dipped = not fresh and (dipped or low[n] < e[21][n])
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


def test_a_dip_under_the_nine_or_twenty_one_day_average_reclaimed_in_a_rise_is_bought() -> None:
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROWS.keys() <= names, f"no row of the page: {sorted(ROWS.keys() - names)}"
    for name, lean in ROWS.items():
        row, buys = card_rows.one(name), 0
        assert (row.lines, row.reads, row.fill) == (("QQQ",), ("QQQ",), "next_open")
        assert row.rule is not None and row.rule.entry in LUK_PULLBACK_BLOCKS
        for seed in range(8):
            bars = _bars(seed)
            days = tuple(bar.day for bar in bars)
            held = [n for n, want in enumerate(row.asked([bars], days)[:, 0]) if want]
            want = _reckoned(bars, _signals(bars, lean))
            assert held == want, f"{name}, market {seed}"
            buys += sum(n - 1 not in want for n in want)
        assert buys >= 8, f"{name}: the markets try too few buys, {buys}"
