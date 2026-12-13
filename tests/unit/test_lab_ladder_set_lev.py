"""Set LEV names each trend rule under its own exit and under each of his three stops."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from test_lab_ladder import _door

from desk.lines import LINES
from lab import presets, rulebook, trials
from lab.ladder_set_epon import epon
from lab.ladder_set_lev import LEV, TREND, TRIED, leveraged


class _Seen(Exception):
    """The stub `go` was handed its cells."""


def test_each_lev_rule_is_named_under_its_own_exit_and_each_of_his_three_stops(
    tmp_path: Path,
) -> None:
    blocks = [name for name, _ in presets.STOP_BLOCKS.values()]
    assert len(TRIED) == 24 and len(set(TRIED)) == 24 and blocks[0] == "fixed_stop"
    for rule in TREND:
        named = [r for r in TRIED if r == rule or r.startswith(f"{rule}[")]
        assert len(named) == 4 and named[0] == rule
        assert [r.partition("|")[2] for r in named[1:]] == blocks
        assert len({rulebook.rule(r) for r in named}) == 4
    held = leveraged(LINES)
    handed: list[tuple[object, ...]] = []

    def stub(*given: object) -> str:
        handed.extend(given[3])  # type: ignore[arg-type]
        raise _Seen

    clock = lambda: datetime(2026, 11, 14, tzinfo=UTC)  # noqa: E731
    with pytest.raises(_Seen):
        epon(tmp_path, _door({}), {}, held, clock, TRIED, go=stub, plan=LEV)
    assert len(handed) == 24 * len(held)
    assert len({trials.name(c) for c in handed}) == len(handed)  # type: ignore[arg-type]
