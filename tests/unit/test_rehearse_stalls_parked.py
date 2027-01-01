"""A stall scene's rehearsal says which lines the desk stopped trading (RB-903)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from test_rehearse_stalls import scripted
from test_running import DIP, ID, MON, _desk

from desk import rehearse


def test_a_stall_scenes_rehearsal_says_which_lines_the_desk_parked_and_that_it_halted_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, _ = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False)
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    assert lived.faults == () and lived.stopped == ()
    said = tuple(w for w in lived.told if "those lines are parked" in w)
    assert said and lived.parked == said, "\n".join(lived.told)
