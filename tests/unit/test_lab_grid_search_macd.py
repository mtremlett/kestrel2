"""His MACD signal length is searched, every setting a try (RB-956; his grid page of 22 December
2026): the MACD line crossing over its signal line, the close over the EMA, buys."""

import random
from datetime import date, timedelta
from decimal import Decimal
from itertools import product
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from desk.store import Bar
from lab import cell, grid, grid_search
from lab.block_own_macd_signal import MacdSignal

FAMILY = "macd_signal_cross"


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


def _slow(
    bars: tuple[Bar, ...], fast: int, slow: int, signal: int, trend: int
) -> tuple[NDArray[np.bool_], NDArray[np.bool_]]:
    """His rule a bar at a time, the lines read by the lab's own signal-line block."""
    closes = [b.close for b in bars]
    over, under = MacdSignal(fast, slow, signal), MacdSignal(fast, slow, signal, down=True)
    enter = np.zeros(len(bars), dtype=np.bool_)
    stay = np.ones(len(bars), dtype=np.bool_)
    ema: Decimal | None = None
    for at, bar in enumerate(bars):
        if at == trend - 1:
            ema = sum(closes[:trend], Decimal(0)) / trend
        elif ema is not None:
            ema += 2 * (bar.close - ema) / (trend + 1)
        crossed, fell = over.see(bar, False), under.see(bar, True)
        enter[at] = crossed and ema is not None and bar.close > ema
        stay[at] = not fell
    return enter, stay


def test_lab_grid_search_tries_his_macd_signal_lengths(tmp_path: Path) -> None:
    """Fast 5 to 12, signal 5 to 12, slow 20 to 60 by 5 and EMA 5 to 201 by 4, each a counted
    try; the fast engine's trades are the slow rule's, trade for trade, under each stop."""
    his: set[tuple[int, ...]] = set(
        product(range(5, 13), range(20, 61, 5), range(5, 13), range(5, 202, 4))
    )
    listed = set(grid_search.WHOLE_RANGES.get(FAMILY, ()))
    assert listed == his, f"{len(his - listed)} of his MACD signal settings are never tried"
    bars = _bars(7, 900)
    settings = ((5, 20, 5, 5), (9, 25, 7, 101), (12, 60, 12, 201), (12, 25, 9, 53))
    found = grid_search.search(FAMILY, bars, settings, tmp_path / "rows")
    assert found.tried == len(settings) * 3, "not a counted row for each setting under each stop"
    slow = cell.under_stops(bars, [_slow(bars, *s) for s in settings])
    assert cell.family(FAMILY, bars, settings) == slow
    assert all(any(answer.values()) for answer in slow), "a setting made no trade to compare"
    #: a steady climb, where the line meets its signal, and a high line after one step, where the
    #: averages' own rounding is larger than the gap between line and signal
    for closes in (range(1000, 301_000, 1000), [10_000_000] * 100 + [10_000_001] * 200):
        made = enumerate(map(Decimal, closes))
        hard = tuple(Bar(date(2010, 1, 4) + timedelta(n), c, c, c, c, 1) for n, c in made)
        with pytest.raises(grid.TooClose):
            grid.macd_signal_cross(grid.prices(hard), ((12, 25, 9, 201),))
