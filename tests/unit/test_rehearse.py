"""The rehearsal: a planted stretch of a day lived through the desk's own step."""

from __future__ import annotations

import importlib
import importlib.util
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import paper, rehearse


def test_a_rehearsed_hour_lives_every_five_minutes_through_the_desks_own_step_and_names_each_fault(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert importlib.util.find_spec("desk.rehearse"), "the desk has no rehearsal of its own step"
    rehearse = importlib.import_module("desk.rehearse")
    monkeypatch.setattr(paper, "dial", Mock(side_effect=paper.NotPaper("account 'U1' is live")))
    desk, _post = _desk(tmp_path)
    start = MON.replace(hour=9, minute=0, second=0, microsecond=0)
    lived = rehearse.lived(desk, start, start + timedelta(hours=1))
    assert lived.steps == 12  # every five minutes, none skipped after a fault
    assert lived.faults[0][0] == start and len(lived.faults) == lived.steps
    assert all("NotPaper" in why for _at, why in lived.faults)
    assert lived.sent == () and lived.counted is False


def test_a_rehearsal_says_what_the_desk_told_him_and_what_its_book_holds_after_the_stretch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(paper, "dial", Mock(side_effect=paper.NotPaper("account 'U1' is live")))
    desk, post = _desk(tmp_path)
    start = MON.replace(hour=9, minute=0, second=0, microsecond=0)
    lived = rehearse.lived(desk, start, start + timedelta(hours=1))
    assert lived.told == tuple(call.args[0] for call in post.call_args_list)
    morning, failed, idle = lived.told
    assert "NOT ready" in morning and "NotPaper: account 'U1' is live" in failed
    assert "not trading" in idle
    assert lived.booked == {}


def test_a_rehearsal_says_which_halts_stand_when_the_stretch_ends(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-903: each scene says what the desk booked, stopped and told."""
    from desk import halt

    monkeypatch.setattr(paper, "dial", Mock(side_effect=paper.NotPaper("account 'U1' is live")))
    desk, _post = _desk(tmp_path)
    start = MON.replace(hour=9, minute=0, second=0, microsecond=0)
    assert rehearse.lived(desk, start, start + timedelta(minutes=5)).stopped == ()
    halt.call(desk.root, start, "a planted halt")
    lived = rehearse.lived(desk, start, start + timedelta(minutes=10))
    assert lived.stopped == ("a planted halt",)
