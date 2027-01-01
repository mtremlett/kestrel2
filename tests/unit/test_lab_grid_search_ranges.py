"""The search tries the levels and lengths he gave (RB-956; his grid page of 22 December 2026)."""

from itertools import product
from pathlib import Path

import numpy as np
import pytest
from test_strategy import _walk

from lab import cell, grid_search, grid_stoch_rsi

FAMILY = "stoch_rsi_two_lengths"


def _rsi(closes: list[float], n: int) -> dict[int, float]:
    """Wilder's `n`-bar RSI by the bar it is read after."""
    moves = [b - a for a, b in zip(closes, closes[1:], strict=False)]
    up = sum(max(m, 0.0) for m in moves[:n]) / n
    down = sum(max(-m, 0.0) for m in moves[:n]) / n
    out = {n: 100.0 * up / (up + down) if down else 100.0}
    for at, move in enumerate(moves[n:], n + 1):
        up = (up * (n - 1) + max(move, 0.0)) / n
        down = (down * (n - 1) + max(-move, 0.0)) / n
        out[at] = 100.0 * up / (up + down) if down else 100.0
    return out


def test_lab_grid_search_tries_his_williams_levels_and_stochastic_length(tmp_path: Path) -> None:
    """Williams %R is searched at his three buy and three sell levels (his -90, -80, -70 are 10,
    20, 30 per cent up from the low; his -30, -20, -10 are 30, 20, 10 down from the high), and
    stochastic RSI at every RSI length with every stochastic length he gave, each try a row."""
    his: set[tuple[int, ...]] = set(product(range(10, 29), (10, 20, 30), (10, 20, 30)))
    left = his - set(grid_search.WHOLE_RANGES["williams_r"])
    assert not left, f"{len(left)} of his Williams settings are never tried, as {min(left)}"
    assert FAMILY in cell.FAMILIES, "his stochastic length is not searched"
    whole = set(product(range(7, 22), (10, 20, 30), (70, 80, 90), range(7, 22)))
    assert set(grid_search.WHOLE_RANGES[FAMILY]) == whole
    walk = _walk(3, 800)
    settings = ((14, 30, 70, 7), (14, 30, 70, 14), (7, 20, 80, 21))
    found = grid_search.search(FAMILY, walk, settings, tmp_path / "two")
    assert found.tried == len(settings) * 3, "not a counted row for each setting under each stop"
    same = grid_search.search("stoch_rsi_revert", walk, ((14, 30, 70),), tmp_path / "one")
    equal = [r.trades for r in found.rows if r.setting == (14, 30, 70, 14)]
    assert equal == [r.trades for r in same.rows]
    closes = [float(b.close) for b in walk]
    for row in found.rows:
        n, buy, _, window = row.setting
        rsi = _rsi(closes, n)
        assert row.refused or row.trades, f"{row.setting} made no trade"
        for bought, _, _, _ in row.trades:
            last = np.array([rsi[at] for at in range(bought - window, bought)])
            room = last.max() - last.min()
            assert last[-1] - last.min() < buy / 100 * room, f"{row.setting} bought unbidden"


@pytest.mark.parametrize(
    ("setting", "said"),
    [
        ((14, 30, 70, 7, 9), "more than four"),
        ((14, 30, 70, 1), "must be at least 2"),
        ((1, 30, 70), "RSI length"),
    ],
)
def test_a_stochastic_setting_of_five_numbers_or_a_length_under_two_is_refused(
    setting: tuple[int, ...], said: str
) -> None:
    """RB-956: a setting is its RSI length, buy and sell, with at most one stochastic length; any
    other shape, and a length under two, is refused by name rather than read as a setting."""
    close = np.linspace(1.0, 50.0, 60) + np.sin(np.arange(60))
    with pytest.raises(ValueError, match=said):
        grid_stoch_rsi.family(close, [setting])
