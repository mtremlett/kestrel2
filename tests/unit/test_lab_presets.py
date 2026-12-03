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
