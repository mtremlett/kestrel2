"""Contract test of lab.presets: a pass's settings at each preset."""

from __future__ import annotations

import pytest
from test_lab_variants import BOOK

from lab import presets
from lab.presets import Overlay, Preset
from lab.spec import Spec


def _kell(span: dict[str, int], order: list[str]) -> Spec:
    row = {"name": "kell_breakout", **BOOK["kell_breakout"]}
    return Spec.parse({**row, "ranges": {"filter": {"n": span, "slow": span}}, "order": order})


def test_a_preset_spreads_its_values_evenly_ends_included() -> None:
    values = tuple(range(5, 202))
    for preset in (Preset.QUICK, Preset.STANDARD, Preset.THOROUGH):
        got = presets.spread(values, preset.value, 7)
        assert len(got) == preset.value and got == tuple(sorted(set(got)))
        assert got[0] == 5 and got[-1] == 201
        assert got == presets.spread(values, preset.value, 7)  # the same ones twice
    assert presets.spread(values, None, 7) == values
    assert presets.spread(values, 2, 7) == (5, 201)
    seen = {v for seed in range(300) for v in presets.spread(tuple(range(8)), 4, seed)}
    assert seen == set(range(8))  # every position, the second included, can be drawn
    assert presets.spread(values, 10, 7) != presets.spread(values, 10, 8)
    row = Spec.parse(
        {"name": "kell_breakout", **BOOK["kell_breakout"], "ranges": {"entry": {"n": [2, 3, 4]}}}
    )
    assert len(presets.settings(row, Preset.STANDARD, 1)) == 3 * len(Overlay)


def test_a_pass_over_budget_is_refused_by_name_never_cut() -> None:
    span = {"from": 5, "to": 201, "step": 1}
    row = _kell(span, ["filter.n < filter.slow"])
    assert len(presets.settings(row, Preset.EXHAUSTIVE, 1)) == 19_306 * len(Overlay)
    with pytest.raises(ValueError, match="kell_breakout: exhaustive is over 100000"):
        presets.settings(_kell(span, []), Preset.EXHAUSTIVE, 1)
    quick = presets.settings(row, Preset.QUICK, 1)
    assert all(s.values[0] < s.values[1] for s in quick)


def test_combos_are_three_to_five_filters_under_the_budget() -> None:
    blocks = [f"b{i}" for i in range(8)]
    sets = presets.combos(blocks, 1)
    assert len(sets) == len(set(sets)) == 56 + 70 + 56
    assert all(3 <= len(s) <= 5 and len(set(s)) == len(s) for s in sets)
    assert sets == presets.combos(blocks, 1) != presets.combos(blocks, 2)
    assert len(sets) * len(Overlay) <= presets.BUDGET
    for bad in (blocks[:2], ["a", "a", "b", "c"], [f"b{i}" for i in range(30)]):
        with pytest.raises(ValueError, match="combos"):
            presets.combos(bad, 1)


def test_a_block_named_twice_is_refused_naming_it() -> None:
    with pytest.raises(ValueError, match="repeated.*rsi"):
        presets.combos(["rsi", "macd", "rsi", "adx"], 1)
    assert len(presets.combos(["rsi", "macd", "adx"], 1)) == 1


def test_a_family_over_budget_is_tried_spaced_then_fine_round_a_setting_and_never_called_whole() -> (  # noqa: E501 - the card's fixed name
    None
):
    span = {"from": 5, "to": 201, "step": 1}
    stops = len(Overlay)
    ordered = _kell(span, ["filter.n < filter.slow"])
    whole = presets.coarse(ordered, 1)
    assert whole.whole and whole.of == 19_306 * stops
    assert len(whole.settings) == 19_306 * stops
    free = _kell(span, [])
    spaced = presets.coarse(free, 1)
    assert not spaced.whole and spaced.of == 197 * 197 * stops
    assert presets.BUDGET // 2 < len(spaced.settings) <= presets.BUDGET
    for place in range(2):
        kept = {s.values[place] for s in spaced.settings}
        assert 5 in kept and 201 in kept
    assert spaced == presets.coarse(free, 1)
    middle = presets.fine(free, presets.Setting((100, 150), Overlay.FIXED), 2)
    assert len(middle) == 5 * 5 * stops and len(set(middle)) == len(middle)
    assert {s.values for s in middle} == {(a, b) for a in range(98, 103) for b in range(148, 153)}
    corner = presets.fine(free, presets.Setting((5, 201), Overlay.NONE), 2)
    assert len(corner) == 3 * 3 * stops
    near = presets.fine(ordered, presets.Setting((100, 101), Overlay.NONE), 2)
    assert near and all(s.values[0] < s.values[1] for s in near)
