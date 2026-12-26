"""His stochastic RSI mean reversion on whole arrays, held to the lab's blocks (RB-879)."""

from collections.abc import Sequence

import numpy as np
from test_strategy import _walk

from desk.store import Bar
from lab.block_oscillators import Unsure
from lab.blocks import BLOCKS
from lab.grid_stoch_rsi import family

#: (length of the RSI and window, buy under, sell over) as per cent: his 7-21, 10-30, 70-90.
SETTINGS = ((14, 20, 80), (7, 10, 90), (21, 30, 70), (10, 20, 70))


def _slow(bars: Sequence[Bar], setting: tuple[int, int, int]) -> list[bool]:
    """In the market after each bar by the lab's own Stoch RSI blocks, up to an unsure bar."""
    n, low, high = setting
    entry = BLOCKS["stoch_rsi_under"].make(n=n, pct=low)
    leave = BLOCKS["stoch_rsi_over"].make(n=n, pct=high)
    holding, out = False, []
    for bar in bars:
        try:
            enters, leaves = entry.see(bar, holding), leave.see(bar, holding)
        except Unsure:
            break
        holding = not leaves if holding else enters
        out.append(holding)
    return out


CUTS = (300, 777, 1200)


def _held(enter: Sequence[bool], stay: Sequence[bool]) -> list[bool]:
    """The position a rule of the fast engine's shape gives."""
    holding, out = False, []
    for buy, keep in zip(enter, stay, strict=True):
        holding = bool(keep) if holding else bool(buy)
        out.append(holding)
    return out


def _agrees(settings: Sequence[tuple[int, int, int]]) -> None:
    """Every setting at every cut of two walks held to the lab's rule, up to the first bar
    either side cannot call; at least half the cases called throughout, and every setting trades."""
    answered = cases = 0
    traded: set[tuple[int, int, int]] = set()
    for seed in (3, 7):
        bars = _walk(seed, 1200)
        close = np.array([float(b.close) for b in bars])
        whole = family(close, settings)
        for row, setting in enumerate(settings):
            expected = _slow(bars, setting)
            if any(expected):
                traded.add(setting)
            for cut in CUTS:
                cases += 1
                enter, stay, unsure = family(close[:cut], [setting])
                where = f"{setting}, walk {seed}, cut {cut}"
                assert enter.shape == stay.shape == unsure.shape == (1, cut), where
                assert enter.dtype == stay.dtype == unsure.dtype == bool, where
                assert [a[0].tolist() for a in (enter, stay, unsure)] == [
                    a[row, :cut].tolist() for a in whole
                ], f"{where}: an earlier answer moved with later bars"
                first = int(unsure[0].argmax()) if unsure[0].any() else cut
                answered += first == cut and len(expected) >= cut
                upto = min(first, len(expected))
                assert _held(enter[0], stay[0])[:upto] == expected[:upto], where
    assert traded == set(settings), set(settings) - traded
    assert answered * 2 >= cases, (answered, cases)


def test_his_stoch_rsi_mean_revert_on_whole_arrays_holds_the_labs_blocks_at_every_setting() -> None:
    """Each setting buys, stays and leaves where the lab's blocks do, reading no later bar."""
    _agrees(SETTINGS)
