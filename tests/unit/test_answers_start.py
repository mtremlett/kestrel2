"""The desk starts the rungs' known answers itself, once, on the first evening round."""

from __future__ import annotations

import inspect
import subprocess
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
import test_command as tc
from test_running import fast_store

from desk import answers_start, keeper, running_notes, running_say


def test_the_first_evening_round_starts_the_known_answers_once_and_a_morning_round_never(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    tc._world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    started: list[dict[str, Any]] = []
    real, broken = subprocess.Popen, [OSError("no room")]

    def popen(args: Any, *rest: Any, **kw: Any) -> Any:
        if "lab.known_answers" not in list(args):
            return real(args, *rest, **kw)
        assert any(f.filename == running_say.__file__ for f in inspect.stack())
        if broken:
            raise broken.pop()
        started.append(kw["env"])
        return Mock()

    monkeypatch.setattr(subprocess, "Popen", popen)
    evening = tc.MON.replace(hour=21, minute=5)
    assert tc._run(tmp_path, tc.MON.replace(hour=15), **tc.KEYS) == 0
    assert started == [] and broken, "a daytime round started the known answers"
    for after in range(3):  # the first start fails: noted, the round goes on, the next starts
        assert tc._run(tmp_path, evening + timedelta(minutes=5 * after), **tc.KEYS) == 0
    assert [env["KESTREL2_DATA"] for env in started] == [str(tmp_path)]
    answers_start.evening(Mock(clock=None, root=tmp_path / "rehearsed"), evening)
    assert tc._run(tmp_path, evening + timedelta(days=1), **tc.KEYS) == 0
    assert len(started) == 2, "a rehearsal started them, or the next evening did not"
    assert any("no room" in n.words for n in running_notes.notes(tmp_path / "desk"))
