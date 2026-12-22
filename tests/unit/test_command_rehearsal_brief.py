"""The rehearsal's tests live one whole day of five-minute steps, once; every other case is a
day of half-hour steps through the same code, which gives the whole day's own verdict."""

from __future__ import annotations

import inspect
from datetime import timedelta
from pathlib import Path

import pytest
import test_command_rehearsal as rehearsal
import test_placing as tp
from test_command import FRI, SUNDAY, _run, _world
from test_reports import END
from test_running import fast_store

from desk import command, day, keeper, running_notes


def test_a_day_of_half_hour_steps_gives_the_whole_days_verdict_and_every_many_day_test_lives_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    answers.update({tp.FILLS: [END], tp.ACCOUNT: tp.EMPTY})
    monkeypatch.setattr(command, "EVERY", timedelta(minutes=30))

    assert _run(tmp_path, SUNDAY, "--rehearse") == 0
    said = capsys.readouterr().out
    assert said.startswith("REHEARSAL GO: Fri 13 Nov lived again in 34 steps at the paper Gateway")
    assert "(0 failed and the next carried on)" in said and "the day's record made" in said
    (scratch,) = (tmp_path / "desk" / "rehearsals").iterdir()
    assert [record.day for record in day.records(scratch)] == [FRI]
    assert [note.what for note in running_notes.notes(scratch)] == ["orders LSE", "orders US"]

    lived = {  # each test of the rehearsal that lives days through the desk's real step
        name: inspect.getsource(test)
        for name, test in vars(rehearsal).items()
        if name.startswith("test_") and "fast_store(" in inspect.getsource(test)
    }
    whole = sorted(name for name, source in lived.items() if "EVERY" not in source)
    assert len(lived) >= 2, "the rehearsal's tests of whole days are no longer found"
    assert not whole, f"every case lives a whole day of five-minute steps, 199 each: {whole}"
