"""The morning line says of halts what is true once the pre-flight has finished: a halt the
pre-flight has just lifted is told as lifted, and one still standing as in force."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
import test_command as tc

from desk import command, halt


def test_a_preflight_that_lifts_its_own_halt_says_lifted_and_one_of_his_still_standing_in_force(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """22 Dec 2026 07:15: the pre-flight read READY and lifted its two halts of 21 Dec, yet told
    him a halt was in force, day 2, and that the desk buys nothing. A NO-GO on a red nightly
    record, then a morning all green: READY, the halt told as lifted, no word of one in force or
    of buying nothing. With his own halt called, both are said again, and his is not lifted."""
    tc._world(monkeypatch)
    tc._elsewhere(monkeypatch)
    desk = tmp_path / "desk"
    desk.mkdir()
    record = tmp_path / "quality.record"
    record.write_text("RED: BROKEN", encoding="utf-8")
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1
    assert "NO-GO" in capsys.readouterr().out
    record.unlink()
    tue = tc.MON + timedelta(days=1)
    assert tc._run(tmp_path, tue, "--preflight", **tc.KEYS) == 0
    line = capsys.readouterr().out
    assert "READY" in line and "lifted the halt" in line and not halt.in_force(desk), line
    assert "IN FORCE" not in line.upper(), f"a halt just lifted was told as in force: {line}"
    assert "buys nothing" not in line, f"a desk free to buy was told it buys nothing: {line}"
    (tmp_path / "quality.record").unlink()  #: that night's own check, not one two sessions old
    his = halt.call(desk, tue, "his word")
    assert tc._run(tmp_path, tue + timedelta(days=1), "--preflight", **tc.KEYS) == 0
    line = capsys.readouterr().out
    assert "BUT NO BUY GOES: a halt is in force" in line and "buys nothing" in line, line
    assert halt.in_force(desk) == (his,) and his.by != command.PREFLIGHT
