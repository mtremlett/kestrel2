"""The Ichimoku cloud rule on whole arrays against a plain walk, past bars only (RB-833)."""

import numpy as np
from numpy.typing import NDArray

from lab.grid_ichimoku import held

SETTINGS = [(7, 22, 44), (9, 26, 52), (10, 30, 60), (20, 60, 120)]


def _walk() -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    rng = np.random.default_rng(8332)
    close = 20000 + np.cumsum(rng.integers(-150, 151, 1200))
    high = close + rng.integers(1, 120, 1200)
    low = close - rng.integers(1, 120, 1200)
    return high.astype(np.float64), low.astype(np.float64), close.astype(np.float64)


def _span(high: NDArray[np.float64], low: NDArray[np.float64], t: int, n: int) -> int:
    return int(max(high[t - n + 1 : t + 1])) + int(min(low[t - n + 1 : t + 1]))


def _plain(
    prices: tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]],
    s: tuple[int, int, int],
) -> list[bool]:
    high, low, close = prices
    short, middle, long_ = s
    out = []
    for t in range(len(close)):
        past = t - middle
        if past < long_ - 1:
            out.append(False)
            continue
        edge_a = _span(high, low, past, short) + _span(high, low, past, middle)
        edge_b = 2 * _span(high, low, past, long_)
        lines = _span(high, low, t, short) > _span(high, low, t, middle)
        out.append(4 * int(close[t]) > max(edge_a, edge_b) and lines)
    return out


def test_the_ichimoku_cloud_on_whole_arrays_holds_the_plain_walk_and_reads_only_past_bars() -> None:
    """Every setting holds the plain walk after every bar, and a cut walk answers as the whole."""
    high, low, close = _walk()
    fast = held(high, low, close, SETTINGS)
    assert fast.shape == (len(SETTINGS), len(close))
    for row, setting in enumerate(SETTINGS):
        plain = _plain((high, low, close), setting)
        assert any(plain) and not all(plain), setting
        assert fast[row].tolist() == plain, setting
    for cut in (300, 777):
        cut_fast = held(high[:cut], low[:cut], close[:cut], SETTINGS)
        assert cut_fast.tolist() == fast[:, :cut].tolist(), cut
