"""The rehearsal's one whole day of five-minute steps, apart: the other tests stay quick."""

from __future__ import annotations

from pathlib import Path

import pytest
import test_placing as tp
from rehearsal_world import fast_store, let_go  # noqa: F401 - closes the held stores
from rehearsal_world import world as _world
from test_command import FRI, SUNDAY, _run
from test_reports import END

from desk import day, keeper, running_notes


def test_the_rehearsal_lives_the_last_session_again_on_its_own_record_with_no_market_trading(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The one whole day of five-minute steps: one run, and nothing else lives in this test."""
    answers = _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    answers.update({tp.FILLS: [END], tp.ACCOUNT: tp.EMPTY})
    assert (_run(tmp_path, SUNDAY, "--rehearse"), capsys.readouterr().out) == (
        0,
        "REHEARSAL GO: Fri 13 Nov lived again in 199 steps at the paper Gateway (0 failed and "
        "the next carried on), no market trading: 0 orders decided, 0 of them sent to the broker "
        "and cancelled, none filled; the account left as found, the day's record made, 5 messages "
        "written and none sent to his phone. NO ORDER REACHED THE BROKER: this rehearsal does not "
        "prove the sending.\n",
    )
    (scratch,) = (tmp_path / "desk" / "rehearsals").iterdir()
    assert [record.day for record in day.records(scratch)] == [FRI]
    assert [note.what for note in running_notes.notes(scratch)] == ["orders LSE", "orders US"]
    assert [path.name for path in (tmp_path / "desk").iterdir()] == ["rehearsals"]
