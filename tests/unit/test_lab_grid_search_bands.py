"""His own Bollinger band reversion is searched, every setting a try (RB-956; his grid page of
22 December 2026): under the lower band over the EMA buys, a close over the middle band sells."""

import random
from datetime import date, timedelta
from decimal import Decimal
from itertools import product
from pathlib import Path

import numpy as np

from desk.store import Bar
from lab import cell, grid_search

FAMILY = "bbands_ema_revert"


def _bars(seed: int, days: int) -> tuple[Bar, ...]:
    """A made-up walk of rising and falling spells in thousandths, so no close sits on a line."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test walk, not a secret
    price, drift, out = 100_000, 0, []
    for n in range(days):
        if n % 150 == 0:
            drift = rng.choice((-150, 250, 250))
        price = max(20_000, price + drift + rng.randint(-1500, 1500))
        close = Decimal(price) / 1000
        spread = Decimal(rng.randint(1, 900)) / 1000
        day = date(2010, 1, 4) + timedelta(n)
        out.append(Bar(day, close, close + spread, close - spread, close, 1000))
    return tuple(out)


def _slow(bars: tuple[Bar, ...], n: int, tenths: int, trend: int) -> tuple[np.ndarray, np.ndarray]:
    """His rule a bar at a time: whether it buys if out, and whether it stays if in."""
    closes = [b.close for b in bars]
    enter = np.zeros(len(bars), dtype=np.bool_)
    stay = np.ones(len(bars), dtype=np.bool_)
    ema, before = None, False
    for at, close in enumerate(closes):
        if at == trend - 1:
            ema = sum(closes[:trend], Decimal(0)) / trend
        elif ema is not None:
            ema += 2 * (close - ema) / (trend + 1)
        if at < n - 1:
            continue
        window = closes[at - n + 1 : at + 1]
        mean = sum(window, Decimal(0)) / n
        dev = (sum(((c - mean) ** 2 for c in window), Decimal(0)) / n).sqrt()
        under = ema is not None and close > ema and close < mean - Decimal(tenths) / 10 * dev
        enter[at], before = under and not before, under
        stay[at] = not close > mean
    return enter, stay


def test_lab_grid_search_tries_his_bollinger_reversion_over_the_ema(tmp_path: Path) -> None:
    """Band length 10 to 30, 1.5 and 2 deviations, EMA 5 to 201, each a counted try; the fast
    engine's trades are the slow rule's, trade for trade, under each stop."""
    his = set(product(range(10, 31), (15, 20), range(5, 202)))
    listed = set(grid_search.WHOLE_RANGES.get(FAMILY, ()))
    assert listed == his, f"{len(his - listed)} of his Bollinger settings are never tried"
    bars = _bars(7, 900)
    settings = ((10, 15, 50), (20, 15, 201), (14, 20, 101), (30, 15, 150))
    found = grid_search.search(FAMILY, bars, settings, tmp_path / "rows")
    assert found.tried == len(settings) * 3, "not a counted row for each setting under each stop"
    slow = cell.under_stops(bars, [_slow(bars, *s) for s in settings])
    assert cell.family(FAMILY, bars, settings) == slow
    assert all(any(answer.values()) for answer in slow), "a setting made no trade to compare"
