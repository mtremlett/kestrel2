"""A HEAVY TEST HAS ROOM ON ITS MACHINE. 27 Dec 2026, eight unit shares where there were sixteen:
checks went red for time alone, tests of 57 to 69 s when alone taking 200 s and more."""

from __future__ import annotations

from pathlib import Path

import pytest

import check


def test_the_heavy_tests_of_every_file_go_to_different_shares(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two files, each lighter than a share, hold four heavy tests each: whole, a file's four run
    side by side on one machine."""
    unit = tmp_path / "tests" / "unit"
    unit.mkdir(parents=True)
    seen: dict[str, float] = {}
    for file in ("test_judge.py", "test_walk.py"):
        names = [f"test_{n}" for n in range(4)]
        (unit / file).write_text("".join(f"def {n}() -> None:\n    pass\n" for n in names))
        seen |= {file: 400.0} | {f"{file}::{n}": 100.0 for n in names}
    for n in range(120):
        (unit / f"test_light{n}.py").write_text("def test_a() -> None:\n    pass\n")
        seen[f"test_light{n}.py"] = 30.0
    monkeypatch.setattr(check, "ROOT", tmp_path)
    shares = [check.shard([check.UNIT_DIR], part, 8, seen) for part in range(1, 9)]
    heavy = [[a for a in share if "light" not in a and "/test_" in a] for share in shares]
    assert all(len(h) == 1 and "::" in h[0] for h in heavy), f"side by side: {heavy}"
    whole = [a for share in shares for a in share if "light" in a]
    assert len(whole) == 120 and not any("::" in a for a in whole), "a light file is parted"


def test_a_share_runs_two_tests_at_once_on_a_machine_of_two_cores() -> None:
    """The last -n is the one pytest takes."""
    command = check.shard(dict(check.FULL)["unit"], 1, 8, {})
    last = len(command) - 1 - command[::-1].index("-n")
    assert command[last + 1] == "2", "more workers than cores slow every heavy test"
