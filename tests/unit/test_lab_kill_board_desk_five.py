"""RB-1277: each of the desk's own five with no stop lines or no range is named nightly."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from test_lab_judge_handoff import DAY, home  # noqa: F401 - the fixture, by this name
from test_lab_judge_trial import AFTER, _door

from desk.command import ROOT
from desk.strategy import STRATEGIES
from lab import judge_handoff, kill_board

WROTE = DAY - timedelta(days=1)
LINES = kill_board.Board(
    kill_board.Deaths(0.9, 0.6, WROTE),
    kill_board.CostLine(0.9, 0.7, WROTE),
    kill_board.TurnoverLine(1e6, 5e5, WROTE),
    kill_board.IndexLine(1.0, 0.99, WROTE),
)


def test_each_of_the_desks_five_with_no_lines_or_no_range_is_named_every_night(
    home: Path,  # noqa: F811 - the fixture above
    capsys: pytest.CaptureFixture[str],
) -> None:
    whole, unranged, *bare = STRATEGIES
    span = kill_board.Range(-0.05, 0.08, 60, WROTE)
    kill_board.keep(home / ROOT, whole, replace(LINES, range=span))
    kill_board.keep(home / ROOT, unranged, LINES)
    for now, ended in ((AFTER, 0), (AFTER + timedelta(days=30), 1)):  #: handed over, then refused
        assert judge_handoff.main(home, _door, now) == ended
        said = capsys.readouterr().out.splitlines()
        assert not [line for line in said if whole in line], "it has its lines and its range"
        mine = " ".join(line for line in said if unranged in line)
        assert "no predicted range" in mine and "no stop lines" not in mine
        for name in bare:
            told = " ".join(line for line in said if name in line)
            assert "no stop lines" in told and "no predicted range" in told, name
    (home / ROOT / kill_board.DEATH_LINES_FILE).write_text("{", encoding="utf-8")
    assert judge_handoff.main(home, _door, AFTER) == 1
    assert f"{whole}: could not tell" in capsys.readouterr().out
