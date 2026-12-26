"""His EMA-distance mean reversion on the fast engine, held to the lab's own rule (RB-826)."""

from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal

from test_strategy import _walk

from desk.store import Bar
from lab import grid, rulebook
from lab.spec import SpecRule

#: (length of the average, per cent under it to buy): his 5 to 201 and 0.5 to 2 per cent.
SETTINGS = (
    (5, Decimal("0.5")),
    (21, Decimal(1)),
    (103, Decimal("1.5")),
    (201, Decimal(2)),
    (201, Decimal("0.5")),
)
CUTS = (300, 777, 1200)


def _slow(bars: Sequence[Bar], n: int, pct: Decimal) -> list[bool]:
    """In the market after each bar by the lab's own EMA-distance rule, a bar at a time."""
    spec = rulebook.specs()["ema_distance_revert"]
    places: dict[str, dict[str, int | Decimal]] = {"entry": {"n": n, "pct": pct}, "exit": {"n": n}}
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


def test_the_ema_distance_family_on_whole_arrays_holds_what_the_labs_rule_holds() -> None:
    """Each setting (a row) and bar (a column) says whether it would buy if out and stay if in."""
    answered = cases = 0
    traded = set()
    family = grid.ema_distance_revert
    for seed in (3, 7):
        bars = _walk(seed, 1200)
        whole = []
        for setting in SETTINGS:
            expected = _slow(bars, *setting)
            if any(expected):
                traded.add(setting)
            for cut in CUTS:
                cases += 1
                try:
                    enter, stay = family(grid.prices(bars[:cut]), [setting])
                except grid.TooClose:
                    continue
                answered += 1
                assert enter.shape == stay.shape == (1, cut), f"{setting} {cut}"
                assert enter.dtype == stay.dtype == bool, f"{setting} {cut}"
                assert _held(enter[0], stay[0]) == expected[:cut], f"{setting}, walk {seed}, {cut}"
                if cut == CUTS[-1]:
                    whole.append((setting, enter[0].tolist(), stay[0].tolist()))
        if whole:
            enter, stay = family(grid.prices(bars), [s for s, _, _ in whole])
            assert enter.tolist() == [e for _, e, _ in whole]
            assert stay.tolist() == [k for _, _, k in whole]
    assert traded == set(SETTINGS)
    assert answered * 2 >= cases
