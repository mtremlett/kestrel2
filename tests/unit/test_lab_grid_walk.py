"""His hourly pairs and his combinations are searched on his lines by one command (RB-830)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from lab import grid_combo_search, grid_mtf_search, grid_orb_search, grind, universe


def test_one_command_walks_his_lines_through_the_pairs_and_the_combinations_and_carries_on(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from lab import grid_walk

    lines = [line.symbol for line in grind.order(universe.UNIVERSE)]
    asked: list[tuple[str, str]] = []

    def pairs(argv: Sequence[str], _env: Mapping[str, str]) -> int:
        asked.append(("pairs", argv[0]))
        if argv[0] == lines[1]:
            raise ValueError(f"{lines[1]}: 0 hours, 0 days before the sealed year")
        return 0

    def combinations(argv: Sequence[str], _env: Mapping[str, str]) -> int:
        if len(argv) == 1:  # the time frames have their own test
            asked.append(("combinations", argv[0]))
        return 0

    monkeypatch.setattr(grid_mtf_search, "main", pairs)
    monkeypatch.setattr(grid_combo_search, "main", combinations)

    def ranges(argv: Sequence[str], _env: Mapping[str, str]) -> int:
        asked.append(("range", argv[0]))
        return 0

    monkeypatch.setattr(grid_orb_search, "main", ranges)
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert grid_walk.main(["2"], env) == 0
    both = [(kind, line) for line in lines[:4] for kind in ("pairs", "combinations", "range")]
    assert asked == both[:6], "his own lines first, each through all three searches"
    said = capsys.readouterr().out
    assert f"2 of {len(lines)} lines" in said, said
    assert f"{lines[1]}: 0 hours" in said, "a line that cannot be searched is named"
    assert grid_walk.main(["2"], env) == 0
    assert asked == both, "the next call goes on with the next lines and asks none again"
    assert f"4 of {len(lines)} lines" in capsys.readouterr().out
    with pytest.raises(ValueError, match="0"):
        grid_walk.main(["0"], env)
