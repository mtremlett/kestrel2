"""The fast engine's MACD, CCI and RSI trend families held to the lab's own slow rule (RB-825)."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from decimal import Decimal
from typing import Any

from test_strategy import _walk

from desk.store import Bar
from lab import grid, rulebook
from lab.spec import SpecRule

#: Each family, by its catalogue row's name, and settings from the ends and middle of his
#: ranges: (fast, slow, trend average), (CCI days, level, average), (CCI days, buy under
#: minus this level, sell over this level) and (RSI days, average).
FAMILIES: tuple[tuple[str, tuple[tuple[int, ...], ...]], ...] = (
    ("macd_zero_cross", ((5, 20, 5), (9, 40, 103), (12, 60, 201))),
    ("cci_trend", ((10, 50, 5), (20, 75, 103), (30, 100, 201))),
    ("cci_mean_revert", ((10, 100, 50), (20, 125, 75), (30, 150, 100))),
    ("rsi_trend_50", ((7, 5), (14, 25), (21, 201))),
)
CUTS = (300, 777, 1200)


def _places(name: str, *s: int) -> dict[str, dict[str, int | Decimal]]:
    """The setting, put in the row's places."""
    if name == "macd_zero_cross":
        pair: dict[str, int | Decimal] = {"n": s[0], "slow": s[1]}
        return {"entry": pair, "exit": pair, "filter": {"n": s[2]}}
    if name == "cci_trend":
        average: dict[str, int | Decimal] = {"n": s[2]}
        return {"entry": {"n": s[0], "level": s[1]}, "exit": average, "filter": average}
    if name == "cci_mean_revert":
        return {"entry": {"n": s[0], "level": s[1]}, "exit": {"n": s[0], "level": s[2]}}
    return {
        "entry": {"n": s[0], "pct": 50},
        "exit": {"n": s[0], "pct": 50},
        "filter": {"n": s[1]},
    }


def _slow(row: str, bars: Sequence[Bar], places: dict[str, dict[str, int | Decimal]]) -> list[bool]:
    """In the market after each bar by the lab's own rule for the catalogue row, a bar at a
    time, at the settings given."""
    spec = rulebook.specs()[row]
    rule = SpecRule(replace(spec, params={**spec.params, **places}))
    holding, out = False, []
    for bar in bars:
        holding = rule.step(bar, holding)
        out.append(holding)
    return out


def _held(enter: Sequence[bool], stay: Sequence[bool]) -> list[bool]:
    """The position a rule of the fast engine's shape gives."""
    holding, out = False, []
    for buy, keep in zip(enter, stay, strict=True):
        holding = bool(keep) if holding else bool(buy)
        out.append(holding)
    return out


def _together(
    family: Callable[..., Any],
    bars: Sequence[Bar],
    done: Sequence[tuple[int | Decimal, ...]],
    alone: tuple[list[list[bool]], list[list[bool]]],
) -> None:
    """Many settings at once answer as each alone did, and later bars change no earlier
    answer."""
    if not done:
        return
    enter, stay = family(grid.prices(bars), done)
    assert (enter.tolist(), stay.tolist()) == alone, f"{done}"
    early, kept = family(grid.prices(bars[: CUTS[0]]), done)
    assert early.tolist() == enter[:, : CUTS[0]].tolist(), f"{done}"
    assert kept.tolist() == stay[:, : CUTS[0]].tolist(), f"{done}"


def _started(seed: int, closes: Sequence[Decimal]) -> list[Bar]:
    """A walk whose first bars close at the prices given, each its own high and low."""
    bars = list(_walk(seed, 1200))
    first = [replace(b, open=c, high=c, low=c, close=c) for b, c in zip(bars, closes, strict=False)]
    return first + bars[len(closes) :]


#: Walks, and two that start where an edge is met: 24 bars still a pound under the 25th close
#: (the RSI reads 100, nothing lost, as the 25-bar average is first seen) and ten that rise
#: (a ten-bar CCI is first read over 50, above the five-bar average).
WALKS = (
    (3, _walk(3, 1200)),
    (7, _walk(7, 1200)),
    (5, _started(5, [_walk(5, 1200)[24].close - 1] * 24)),
    (9, _started(9, [Decimal(90 + n) for n in range(10)])),
)


def test_each_momentum_family_holds_what_the_labs_rule_holds() -> None:
    """Each family is given the bars' prices and a list of settings, and says for each setting
    (a row) and bar (a column) whether it would enter if out and whether it stays if in."""
    answered = cases = 0
    traded = set()
    for seed, bars in WALKS:
        for name, settings in FAMILIES:
            family = getattr(grid, name)
            done, enters, stays = [], [], []
            for setting in settings:
                expected = _slow(name, bars, _places(name, *setting))
                if any(expected):
                    traded.add((name, setting))
                for cut in CUTS:
                    cases += 1
                    try:
                        enter, stay = family(grid.prices(bars[:cut]), [setting])
                    except grid.TooClose:
                        continue
                    answered += 1
                    assert enter.shape == stay.shape == (1, cut), f"{name} {setting} {cut}"
                    assert enter.dtype == stay.dtype == bool, f"{name} {setting} {cut}"
                    found = _held(enter[0], stay[0])
                    assert found == expected[:cut], f"{name} {setting}, walk {seed}, {cut}"
                    if cut == CUTS[-1]:
                        done.append(setting)
                        enters.append(enter[0].tolist())
                        stays.append(stay[0].tolist())
            _together(family, bars, done, (enters, stays))
    # every setting is held somewhere, so none is passed by holding nothing
    assert traded == {(name, setting) for name, settings in FAMILIES for setting in settings}
    assert answered * 2 >= cases
