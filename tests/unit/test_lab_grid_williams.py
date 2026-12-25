"""His Williams %R mean reversion on the fast engine, held to the lab's own rule (RB-825)."""

from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal

from test_strategy import _walk

from desk.store import Bar
from lab import grid, grid_williams, rulebook
from lab.spec import SpecRule

#: (length, per cent of the range from its bottom to buy, per cent from its top to sell):
#: his minus 90, 80 and 70 to buy and minus 30, 20 and 10 to sell, length 10 to 28.
SETTINGS = ((10, 10, 10), (14, 20, 20), (28, 30, 30), (10, 30, 10), (28, 10, 30))
CUTS = (300, 777, 1200)


def _slow(bars: Sequence[Bar], n: int, low: int, high: int) -> list[bool]:
    """In the market after each bar by the lab's own Williams rule, a bar at a time."""
    spec = rulebook.specs()["williams_r"]
    places = {"entry": {"n": n, "pct": low}, "exit": {"n": n, "pct": high}}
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


def _one_walk(seed: int, traded: set[tuple[int, ...]]) -> tuple[int, int]:
    """Every setting at every cut of one walk held to the lab's rule: (answered, cases)."""
    bars, answered, cases, whole = _walk(seed, 1200), 0, 0, []
    for setting in SETTINGS:
        expected = _slow(bars, *setting)
        if any(expected):
            traded.add(setting)
        for cut in CUTS:
            cases += 1
            try:
                enter, stay = grid_williams.williams_r(grid.prices(bars[:cut]), [setting])
            except grid.TooClose:
                continue
            answered += 1
            assert enter.shape == stay.shape == (1, cut), f"{setting} {cut}"
            assert enter.dtype == stay.dtype == bool, f"{setting} {cut}"
            assert _held(enter[0], stay[0]) == expected[:cut], f"{setting}, walk {seed}, {cut}"
            if cut == CUTS[-1]:
                whole.append((setting, enter[0].tolist(), stay[0].tolist()))
    if whole:
        enter, stay = grid_williams.williams_r(grid.prices(bars), [s for s, _, _ in whole])
        assert enter.tolist() == [e for _, e, _ in whole]
        assert stay.tolist() == [k for _, _, k in whole]
    return answered, cases


def test_the_williams_family_on_whole_arrays_holds_what_the_labs_rule_holds() -> None:
    """Each setting (a row) and bar (a column) says whether it would buy if out and stay if in."""
    traded: set[tuple[int, ...]] = set()
    counts = [_one_walk(seed, traded) for seed in (3, 7)]
    assert traded == set(SETTINGS)
    assert sum(a for a, _ in counts) * 2 >= sum(c for _, c in counts)
    flat = [replace(_walk(3, 1)[0], high=Decimal(10), low=Decimal(10), close=Decimal(10))] * 40
    enter, _ = grid_williams.williams_r(grid.prices(flat), list(SETTINGS))
    assert not enter.any()
