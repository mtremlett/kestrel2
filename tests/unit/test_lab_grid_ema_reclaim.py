"""His EMA pullback and reclaim on whole arrays, in its own file, held to the lab rule (RB-880)."""

from collections.abc import Mapping, Sequence
from dataclasses import replace

import numpy as np
import pytest
from test_strategy import _walk

from desk.store import Bar
from lab import rulebook
from lab.block_oscillators import Unsure
from lab.grid_ema_reclaim import family
from lab.spec import SpecRule

NAME = "ema_pullback_reclaim"
#: (trend, entry average, RSI length, RSI max): his 5-201, 5-201 under the trend, 7-21, 55-70.
Setting = tuple[int, int, int, int]
SETTINGS: tuple[Setting, ...] = (
    (165, 45, 14, 62),
    (50, 10, 7, 70),
    (201, 20, 21, 55),
    (100, 30, 10, 65),
)


def _places(*setting: int) -> Mapping[str, Mapping[str, int]]:
    """The lab rule's places for one setting of the fast family."""
    trend, entry, rsi, most = setting
    return {
        "entry": {"n": trend, "fast": entry},
        "exit": {"n": trend},
        "filter": {"n": rsi, "pct": most},
    }


def _slow(bars: Sequence[Bar], setting: tuple[int, ...]) -> list[bool]:
    """In the market after each bar by the lab's own rule, a bar at a time, up to an unsure bar."""
    spec = rulebook.specs()[NAME]
    places = _places(*setting)
    params = {p: {**spec.params[p], **places.get(p, {})} for p in spec.params}
    rule = SpecRule(replace(spec, params=params))
    holding, out = False, []
    for bar in bars:
        try:
            holding = rule.step(bar, holding)
        except Unsure:
            break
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


def _agrees(settings: Sequence[Setting]) -> None:
    """Every setting at every cut of two walks held to the lab's rule, up to the first bar
    either side cannot call; at least half the cases called throughout, and every setting trades."""
    answered = cases = 0
    traded: set[Setting] = set()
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


def test_his_ema_pullback_reclaim_on_whole_arrays_holds_the_labs_rule_at_every_setting() -> None:
    """Each setting buys, stays and leaves where the lab's rule does, reading no later bar."""
    _agrees(SETTINGS)


def test_an_entry_average_not_under_the_trend_is_refused() -> None:
    """The lab's order, entry average under the trend, holds here too."""
    with pytest.raises(ValueError, match="under the trend"):
        family(np.arange(300.0), [(20, 20, 14, 62)])
