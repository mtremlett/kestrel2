"""The search tries his Bollinger reversion over its EMA (his grid page of 22 December 2026)."""

from itertools import product
from pathlib import Path

import numpy as np
from test_strategy import _walk

from lab import cell, grid, grid_search, search_waves

FAMILY = "bbands_ema_revert"


def _slow(closes: list[float], n: int, tenths: int, length: int) -> tuple[list[bool], list[bool]]:
    """His rule bar by bar: whether it buys after each bar, and whether it stays."""
    average = 0.0
    before, enter, stay = False, [], []
    for at, close in enumerate(closes):
        if at == length - 1:
            average = sum(closes[:length]) / length
        elif at >= length:
            average += (close - average) * 2 / (length + 1)
        both, kept = False, True
        if at >= n - 1:
            window = closes[at - n + 1 : at + 1]
            mean = sum(window) / n
            spread = (sum((c - mean) ** 2 for c in window) / n) ** 0.5
            both = at >= length - 1 and average < close < mean - tenths / 10 * spread
            kept = close <= mean
        enter.append(both and not before)
        stay.append(kept)
        before = both
    return enter, stay


def test_lab_grid_search_tries_his_bollinger_reversion_over_the_ema(tmp_path: Path) -> None:
    """Every band length, EMA length and width of his is listed, searched under each stop, and
    answered as the rule reads bar by bar; its wave can judge a setting's neighbours."""
    his = set(product(range(10, 31), (15, 17, 20), range(5, 202)))
    assert set(grid_search.WHOLE_RANGES.get(FAMILY, ())) == his, "his settings are not searched"
    walk = _walk(3, 800)
    settings = ((20, 20, 201), (10, 15, 50), (30, 17, 100))
    found = grid_search.search(FAMILY, walk, settings, tmp_path / "bands")
    assert found.tried == len(settings) * 3, "not a counted row for each setting under each stop"
    enter, stay = cell.FAMILIES[FAMILY](grid.prices(walk), settings)
    closes = [float(b.close) for b in walk]
    for at, (n, tenths, length) in enumerate(settings):
        buys, stays = _slow(closes, n, tenths, length)
        assert np.array_equal(enter[at], buys), f"{settings[at]} buys where his rule does not"
        assert np.array_equal(stay[at][n - 1 :], stays[n - 1 :]), f"{settings[at]} sells unbidden"
    assert any(row.trades for row in found.rows), "no setting made a trade"
    for row in found.rows:
        buys, _ = _slow(closes, *row.setting)
        assert all(buys[bought - 1] for bought, _, _, _ in row.trades), f"{row.setting} unbidden"
    assert all(len(values) >= 3 for values in search_waves.GRIDS[FAMILY])
