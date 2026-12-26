"""His RSI momentum over an EMA on whole arrays, held to the lab's own rule (RB-880)."""

from collections.abc import Mapping, Sequence
from dataclasses import replace

import numpy as np
from test_strategy import _walk

from desk.store import Bar
from lab import rulebook
from lab.block_oscillators import Unsure
from lab.grid_rsi_momentum import family
from lab.spec import SpecRule

NAME = "rsi_momentum_ema"
#: (trend average, exit average, RSI length, buy cross, sell over), inside his ranges.
SETTINGS = (
    (165, 45, 14, 51, 73),
    (50, 10, 7, 45, 65),
    (201, 100, 21, 60, 85),
    (100, 20, 10, 50, 70),
)
CUTS = (300, 777, 1200)


def _places(*setting: int) -> Mapping[str, Mapping[str, int]]:
    """The lab rule's places for one setting of the fast family."""
    trend, leave, rsi, buy, sell = setting
    return {
        "entry": {"n": rsi, "pct": buy},
        "exit": {"n": rsi, "pct": sell},
        "stop": {"n": leave},
        "filter": {"n": trend},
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


def _held(enter: Sequence[bool], stay: Sequence[bool]) -> list[bool]:
    """The position a rule of the fast engine's shape gives."""
    holding, out = False, []
    for buy, keep in zip(enter, stay, strict=True):
        holding = bool(keep) if holding else bool(buy)
        out.append(holding)
    return out


def _agrees(settings: Sequence[tuple[int, ...]]) -> None:
    """Every setting at every cut of two walks held to the lab's rule, up to the first bar
    either side cannot call; at least half the cases called throughout, and every setting trades."""
    answered = cases = 0
    traded: set[tuple[int, ...]] = set()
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


def test_his_rsi_momentum_over_an_ema_on_whole_arrays_holds_the_labs_rule_at_every_setting() -> (
    None
):
    """Each setting buys, stays and leaves where the lab's rule does, reading no later bar."""
    _agrees(SETTINGS)
