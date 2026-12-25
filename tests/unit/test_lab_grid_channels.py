"""The fast engine's three channel breakout families, held to the lab's own slow rule for each
catalogue row at several settings at once (RB-824, RB-825)."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from decimal import Decimal
from typing import Any

from test_strategy import _walk

from desk.store import Bar
from lab import grid, grid_channels, rulebook
from lab.spec import SpecRule

#: Each family, by its catalogue row's name, and settings from the ends and middle of his
#: ranges: (n_hi, n_lo, average), (average, true range days, mult) and (band, look, k).
FAMILIES: tuple[tuple[str, tuple[tuple[int | Decimal, ...], ...]], ...] = (
    ("donchian_breakout", ((10, 8, 5), (45, 44, 105), (80, 80, 201), (10, 80, 5))),
    (
        "keltner_breakout",
        ((5, 10, Decimal("1.5")), (103, 15, Decimal("2")), (201, 20, Decimal("2.5"))),
    ),
    (
        "bb_squeeze_breakout",
        ((10, 10, Decimal("1.5")), (25, 25, Decimal("2")), (40, 40, Decimal("2.5"))),
    ),
)
CUTS = (300, 777, 1200)


def _places(name: str, *s: int | Decimal) -> dict[str, dict[str, int | Decimal]]:
    """The setting, put in the row's places."""
    if name == "donchian_breakout":
        return {
            "entry": {"n": s[0]},
            "exit": {"n": s[1]},
            "stop": {"n": s[2]},
            "filter": {"n": s[2]},
        }
    if name == "keltner_breakout":
        return {"entry": {"n": s[0], "atr": s[1], "mult": s[2]}, "exit": {"n": s[0]}}
    return {"entry": {"n": s[0], "look": s[1], "k": s[2]}, "exit": {"n": s[0]}}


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


def test_each_channel_family_holds_what_the_labs_rule_holds() -> None:
    """Each family is given the bars' prices and a list of settings, and says for each setting
    (a row) and bar (a column) whether it would enter if out and whether it stays if in."""
    answered = cases = 0
    traded = set()
    for seed in (3, 7):
        bars = _walk(seed, 1200)
        for name, settings in FAMILIES:
            family = getattr(grid_channels, name)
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
