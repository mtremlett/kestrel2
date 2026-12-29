"""A rehearsal's own fills are those made after it began."""

from datetime import datetime
from pathlib import Path

import pytest
import test_placing as tp
from rehearsal_world import fast_store, let_go  # noqa: F401 - closes the held stores
from rehearsal_world import world as _world
from test_command import SUNDAY, _run
from test_paper import _but
from test_reports import BOUGHT, END, LISTED

from desk import keeper, placing, running
from desk.running_notes import Desk


def test_a_fill_already_there_at_the_start_is_not_the_rehearsals_own(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    answers = _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    old, new = (
        _but(_but(_but(BOUGHT, 4, name), 14, f"e859.{name}.01.01"), 26, f"20261113-rsi2-{name}")
        for name in ("IB1T", "MSTR")
    )
    answers.update({tp.FILLS: [old, END], tp.ACCOUNT: tp.EMPTY})
    seen: list[list[str]] = []

    def step(desk: Desk, at: datetime) -> None:
        if not seen:  #: the old one is corrected (.02) and a new one made
            answers[tp.FILLS] = [_but(old, 14, "e859.IB1T.01.02"), new, END]
            broker = placing.Paper(LISTED, desk.root, lambda: at, desk.door)
            seen.append([fill.execution_id for fill in broker.fills()])

    monkeypatch.setattr(running, "step", step)
    _run(tmp_path, SUNDAY, "--rehearse")
    assert seen == [["e859.MSTR.01.01"]]
