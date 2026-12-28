"""A red morning check is short on his phone and whole on the desk's own records (RB-705)."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
import test_command as tc

from desk import command, running, running_say


def test_a_red_check_of_many_lines_is_short_on_his_phone_and_whole_on_the_record(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Twenty wrong prices on one morning: his phone gets the check, the count and the first in
    under 300 characters; the pre-flight's line and its verdict file keep all twenty."""
    tc._world(monkeypatch)
    wrong = [f"L{n:02} 2026-11-13: the close held is 101, the broker's is 99" for n in range(20)]
    row = f"RED: {'; '.join(wrong)} at 2026-11-15T23:15Z\n"
    (tmp_path / "quality.record").write_text(row, encoding="utf-8")
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1
    desk, line = tmp_path / "desk", capsys.readouterr().out
    checks = json.loads((desk / "preflight.json").read_text(encoding="utf-8"))["checks"]
    (reason,) = (c["reason"] for c in checks if c["name"] == command.QUALITY)
    assert all(one in reason and one in line for one in wrong)
    phone = Mock(return_value=1)
    home = replace(command._desk(desk, phone, tmp_path), mail=None)
    running_say._say(home, tc.MON + timedelta(hours=1), running.UNASKED)
    (said,) = {str(c.args[0]) for c in phone.call_args_list if command.QUALITY in str(c.args[0])}
    assert "stops no buying" in said and "L00" in said and "(20 in all)" in said, said
    assert len(said) < 300, f"{len(said)} characters: {said[:200]}"
