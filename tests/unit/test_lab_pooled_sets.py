"""The pooled search's settings, chosen before any run (RB-858)."""

from __future__ import annotations

import pytest

from lab import pooled_sets, rulebook


def test_each_familys_pooled_settings_are_written_down_small_and_a_changed_set_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every rule book row with ranges has two to twenty settings written down, each of its own
    range values and order rules; a set changed without its mark, or an unknown row, is refused."""
    specs = rulebook.specs()
    assert pooled_sets.POOLED_PER_FAMILY == 20
    assert set(pooled_sets.POOLED_FAMILY_SETS) == {
        name for name, spec in specs.items() if spec.ranges
    }
    for family, chosen in pooled_sets.POOLED_FAMILY_SETS.items():
        spec = specs[family]
        assert 2 <= len(chosen) <= pooled_sets.POOLED_PER_FAMILY, family
        assert len(set(chosen)) == len(chosen), family
        for values in chosen:
            assert len(values) == len(spec.ranges), (family, values)
            ranges = spec.ranges.values()
            assert all(v in r for v, r in zip(values, ranges, strict=True)), (family, values)
            assert spec.ordered(values), (family, values)
        assert pooled_sets.chosen(family) == chosen
    with pytest.raises(KeyError, match="no_such_rule"):
        pooled_sets.chosen("no_such_rule")
    family, written = next(iter(pooled_sets.POOLED_FAMILY_SETS.items()))
    monkeypatch.setattr(
        pooled_sets, "POOLED_FAMILY_SETS", {**pooled_sets.POOLED_FAMILY_SETS, family: written[1:]}
    )
    with pytest.raises(ValueError, match=family):
        pooled_sets.chosen(family)
