"""A pre-flight that lifts its own halt says so, never that a halt is in force."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from test_command import KEYS, MON, _run, _world

from desk import command, halt


def test_a_ready_preflight_that_lifts_its_own_halt_never_says_a_halt_is_in_force(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A red nightly record makes a NO-GO and its halt; the next morning's, every record green,
    is READY, lifts that halt and tells it as lifted; while his own halt stands it still says so."""
    _world(monkeypatch)
    desk = tmp_path / "desk"
    desk.mkdir(exist_ok=True)
    (desk / "deep.record").write_text("RED: BROKEN", encoding="utf-8")
    assert _run(tmp_path, MON, "--preflight", **KEYS) == 1
    (own,) = halt.in_force(desk)
    assert own.by == command.PREFLIGHT
    (desk / "deep.record").unlink()
    capsys.readouterr()
    tue = MON + timedelta(days=1)

    assert _run(tmp_path, tue, "--preflight", **KEYS) == 0 and not halt.in_force(desk)
    said = capsys.readouterr().out.splitlines()[-1]
    for untrue in ("IN FORCE", "a halt is in force", "buys nothing"):
        assert untrue not in said, f"the halt is lifted and the line still says '{untrue}': {said}"
    assert "READY" in said and "lifted" in said.lower() and own.since in said

    his = halt.call(desk, tue, "his word")
    assert _run(tmp_path, tue, "--preflight", **KEYS) == 0 and halt.in_force(desk) == (his,)
    said = capsys.readouterr().out.splitlines()[-1]
    assert "READY, BUT NO BUY GOES: a halt is in force" in said and "buys nothing" in said
