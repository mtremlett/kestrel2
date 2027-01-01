"""The desk starts the rungs' known answers itself, once, on the first morning round."""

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
    morning = tc.MON.replace(hour=6, minute=0)  #: the window's first round
    early = (
        tc.MON.replace(hour=5, minute=59),
        tc.MON.replace(hour=8, minute=0),
        tc.MON.replace(hour=15, minute=0),
    )
    for at in early:
        assert tc._run(tmp_path, at, **tc.KEYS) == 0
        assert started == [] and broken, f"a round at {at:%H:%M} started the known answers"
    assert tc._run(tmp_path, morning, **tc.KEYS) == 0  # the 06:00 start fails: noted, round goes on
    assert not broken, "the 06:00 round did not try to start the known answers"
    for after in (5, 10):  # the next round before 08:00 tries again, and the one after starts none
        assert tc._run(tmp_path, morning + timedelta(minutes=after), **tc.KEYS) == 0
    assert [env["KESTREL2_DATA"] for env in started] == [str(tmp_path)]
    answers_start.evening(Mock(clock=None, root=tmp_path / "rehearsed"), morning)
    assert tc._run(tmp_path, morning + timedelta(days=1), **tc.KEYS) == 0
    assert len(started) == 2, "a rehearsal started them, or the next morning did not"
    assert any("no room" in n.words for n in running_notes.notes(tmp_path / "desk"))
    broken.append(OSError("no room"))  # the start fails, and its day's record cannot be cleared
    monkeypatch.setattr(Path, "unlink", Mock(side_effect=OSError("locked")))
    assert tc._run(tmp_path, morning + timedelta(days=2), **tc.KEYS) == 0
    assert any(
        "could not be cleared" in n.words and "no room" in n.words
        for n in running_notes.notes(tmp_path / "desk")
    )
