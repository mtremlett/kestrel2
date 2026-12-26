"""Wilder's ADX filter on whole arrays against the lab's own bar-by-bar rule (RB-830)."""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np

from desk.store import Bar
from lab.block_trend import AdxOver
from lab.grid_adx import held

SETTINGS = [(n, pct) for n in (7, 14, 28) for pct in (10, 15, 20, 25)]


def _bars() -> list[Bar]:
    """A made-up line of 900 days in pence, each high and low a little off its close."""
    rng = np.random.default_rng(830)
    closes = np.round(20000 * np.exp(np.cumsum(rng.normal(0.0, 0.015, 900))))
    out = []
    for n, close in enumerate(closes):
        top = int(close) + int(rng.integers(1, 200))
        bottom = int(close) - int(rng.integers(1, 200))
        price = Decimal(int(close))
        out.append(
            Bar(date(2015, 1, 1) + timedelta(n), price, Decimal(top), Decimal(bottom), price, 1000)
        )
    return out


def test_his_adx_filter_on_whole_arrays_holds_the_labs_own_rule_at_every_setting() -> None:
    """Every setting holds the lab's own rule after every bar, and reads no later bar."""
    bars = _bars()
    high = np.array([float(b.high) for b in bars])
    low = np.array([float(b.low) for b in bars])
    fast = held(high, low, SETTINGS)
    assert fast.shape == (len(SETTINGS), len(bars))
    for row, (n, pct) in enumerate(SETTINGS):
        block = AdxOver(n, pct)
        plain = [block.see(bar, False) for bar in bars]
        assert any(plain) and not all(plain), (n, pct)
        assert fast[row].tolist() == plain, (n, pct)
    for cut in (200, 555):
        assert held(high[:cut], low[:cut], SETTINGS).tolist() == fast[:, :cut].tolist(), cut
