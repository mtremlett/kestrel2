"""Rate-of-change momentum on whole arrays against a plain bar-by-bar walk (RB-833)."""

from fractions import Fraction

import numpy as np
from numpy.typing import NDArray

from lab.grid_roc import held

SETTINGS = [(n, level) for n in (5, 21, 63, 252) for level in (0, 2, 5)]


def _walk() -> NDArray[np.float64]:
    moves = np.random.default_rng(833).normal(0.0, 0.02, 1200)
    return np.asarray(np.round(20000 * np.exp(np.cumsum(moves))), dtype=np.float64)


def _plain(close: NDArray[np.float64], length: int, level: int) -> list[bool]:
    return [
        t >= length
        and Fraction(int(close[t])) * 100 > Fraction(int(close[t - length])) * (100 + level)
        for t in range(len(close))
    ]


def test_rate_of_change_on_whole_arrays_holds_what_the_plain_walk_holds() -> None:
    """Every setting holds the plain walk's answer after every bar, and reads no later bar."""
    close = _walk()
    fast = held(close, SETTINGS)
    assert fast.shape == (len(SETTINGS), len(close))
    for row, (length, level) in enumerate(SETTINGS):
        plain = _plain(close, length, level)
        assert any(plain) and not all(plain), (length, level)
        assert fast[row].tolist() == plain, (length, level)
    for cut in (300, 777):
        assert held(close[:cut], SETTINGS).tolist() == fast[:, :cut].tolist(), cut
