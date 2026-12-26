"""The pooled search's sets (RB-858): a few settings a family, fixed from its ranges alone."""

from __future__ import annotations

import ast
from pathlib import Path

from lab import pooled_sets, rulebook

#: what the file that fixes the sets may read: the family's ranges and plain arithmetic
ALLOWED = {"__future__", "collections.abc", "decimal", "itertools", "math"}
ALLOWED |= {"lab.spec", "lab.presets"}


def test_each_family_has_a_small_set_fixed_before_any_run_inside_its_own_ranges() -> None:
    """Every ranged family's set is one to twenty settings from its own ranges, order kept,
    none twice, the same each call, and made by a file that reads no price, store or score."""
    specs = {name: spec for name, spec in rulebook.specs().items() if spec.ranges}
    assert len(specs) >= 40
    assert pooled_sets.MOST == 20
    for name, spec in specs.items():
        chosen = pooled_sets.chosen(spec)
        assert 1 <= len(chosen) <= pooled_sets.MOST, (name, len(chosen))
        assert len(set(chosen)) == len(chosen), name
        assert chosen == pooled_sets.chosen(spec), name
        ranges = list(spec.ranges.values())
        for values in chosen:
            assert len(values) == len(ranges), name
            assert all(v in r for v, r in zip(values, ranges, strict=True)), (name, values)
            assert spec.ordered(values), (name, values)
        for i, r in enumerate(ranges):
            assert len({values[i] for values in chosen}) >= min(2, len(r)), (name, i)
    tree = ast.parse(Path(pooled_sets.__file__).read_text(encoding="utf-8"))
    read = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    read |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert read <= ALLOWED, read - ALLOWED
