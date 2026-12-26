"""His money flow mean reversion on whole arrays, held to the lab's own blocks (RB-879)."""

import importlib
import importlib.util
import random
from collections.abc import Sequence
from dataclasses import replace

import numpy as np
import pytest
from numpy.typing import NDArray
from test_strategy import _walk

from desk.store import Bar
from lab.blocks import BLOCKS

#: (money flow length, buy under, sell over): his 7-21, 20-40, 60-80.
SETTINGS = ((14, 20, 80), (7, 30, 70), (21, 40, 60), (10, 30, 80))
CUTS = (300, 777, 1200)


def _bars(seed: int) -> tuple[Bar, ...]:
    """A planted walk whose volume changes every day, so money flow differs from price alone."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test walk, not a secret
    return tuple(replace(b, volume=rng.randint(100, 5000)) for b in _walk(seed, 1200))


def _slow(bars: Sequence[Bar], setting: tuple[int, int, int]) -> list[bool]:
    """In the market after each bar by the lab's own money flow blocks, a bar at a time."""
    n, low, high = setting
    entry = BLOCKS["mfi_under"].make(n=n, pct=low)
    leave = BLOCKS["mfi_over"].make(n=n, pct=high)
    holding, out = False, []
    for bar in bars:
        enters, leaves = entry.see(bar, holding), leave.see(bar, holding)
        holding = not leaves if holding else enters
        out.append(holding)
    return out


def _held(enter: Sequence[bool], stay: Sequence[bool]) -> list[bool]:
    """The position a rule of the fast engine's shape gives."""
    holding, out = False, []
    for buy, keep in zip(enter, stay, strict=True):
        holding = bool(keep) if holding else bool(buy)
        out.append(holding)
    return out


def _arrays(bars: Sequence[Bar]) -> list[NDArray[np.float64]]:
    """Highs, lows, closes and volumes as floats."""
    return [
        np.array([float(getattr(b, f)) for b in bars]) for f in ("high", "low", "close", "volume")
    ]


def test_his_money_flow_revert_in_its_named_file_holds_the_labs_blocks_at_every_setting() -> None:
    assert importlib.util.find_spec("lab.grid_money_flow") is not None, "no fast money flow file"
    family = importlib.import_module("lab.grid_money_flow").family
    answered = cases = 0
    traded: set[tuple[int, int, int]] = set()
    for seed in (3, 7):
        bars = _bars(seed)
        cols = _arrays(bars)
        whole = family(*cols, SETTINGS, line="WALK")
        for row, setting in enumerate(SETTINGS):
            expected = _slow(bars, setting)
            traded.update([setting] if any(expected) else [])
            for cut in CUTS:
                cases += 1
                enter, stay, unsure = family(*(c[:cut] for c in cols), [setting], line="WALK")
                where = f"{setting}, walk {seed}, cut {cut}"
                assert enter.shape == stay.shape == unsure.shape == (1, cut), where
                assert enter.dtype == stay.dtype == unsure.dtype == bool, where
                assert [a[0].tolist() for a in (enter, stay, unsure)] == [
                    a[row, :cut].tolist() for a in whole
                ], f"{where}: an earlier answer moved with later bars"
                first = int(unsure[0].argmax()) if unsure[0].any() else cut
                answered += first == cut
                assert _held(enter[0], stay[0])[:first] == expected[:first], where
    assert traded == set(SETTINGS), f"settings that never traded: {set(SETTINGS) - traded}"
    assert answered * 2 >= cases, f"only {answered} of {cases} cases called throughout"
    still = _bars(5)[0].close
    flat = [replace(b, open=still, high=still, low=still, close=still) for b in _bars(5)[:200]]
    enter, _, _ = family(*_arrays(flat), SETTINGS, line="FLAT")
    assert not enter.any(), "a line with no money moved was bought"
    high, low, close, volume = _arrays(_bars(3))
    for bad in (np.nan, -1.0):
        broken = volume.copy()
        broken[500] = bad
        with pytest.raises(ValueError, match="WALK"):
            family(high, low, close, broken, SETTINGS, line="WALK")
