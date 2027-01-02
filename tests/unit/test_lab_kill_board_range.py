"""At the hand-off the range of results a strategy's own history predicts is written beside its
stop lines, once, and moves none of them."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from test_lab_judge_handoff import (  # noqa: F401 - the fixtures, by these names
    DAY,
    RECORD,
    _falling,
    filed_before,
    home,
)
from test_lab_judge_trial import AFTER, _answer

from desk.command import ROOT
from lab import history_bars, judge_backtest, judge_handoff, kill_board
from lab.judge_final import Verdict

NAME, SESSIONS = "dual_momentum", 60


@pytest.mark.usefixtures("filed_before")
def test_a_strategy_handed_to_paper_has_its_predicted_range_written_once_beside_its_stop_lines(
    home: Path,  # noqa: F811
) -> None:
    """Every stretch of sixty sessions of its own sealed backtest, its lowest twentieth and its
    highest left out. The same night again makes nothing anew."""
    root, door = home / ROOT, _falling()
    file = root / kill_board.DEATH_LINES_FILE
    file.unlink()
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, NAME)
    assert judge_handoff.main(home, door, AFTER) == 0
    first = json.loads(file.read_text(encoding="utf-8"))[NAME]
    assert "range" in first, f"no predicted range is written beside {sorted(first)}"

    own = judge_backtest.one(
        NAME,
        judge_backtest.Read(lambda f: [b for b in door(f) if b.day <= history_bars.SEALED_TO]),
    )
    worth = np.array(own["equity"], dtype=float)
    gains = worth[SESSIONS:] / worth[:-SESSIONS] - 1
    low, high = np.quantile(gains, (0.05, 0.95))
    assert first["range"]["sessions"] == SESSIONS
    assert first["range"]["low"] == pytest.approx(low)
    assert first["range"]["high"] == pytest.approx(high)
    assert first["range"]["written"] == DAY.isoformat()
    assert low < high

    before = file.read_bytes()
    judge_handoff.main(home, _falling(changed=True), AFTER)
    assert file.read_bytes() == before, "the same night again wrote it anew"


@pytest.mark.parametrize(
    ("closes", "said"),
    [
        ([100.0, 90.0] * 40, ""),
        ([100.0, 90.0] * 39 + [100.0], "ValueError: history too short: 79 closes, 80 needed"),
        ([100.0, 90.0] * 40 + [0.0], "ValueError: backtest has a close that is no positive number"),
    ],
    ids=["just long enough", "one close short", "an account of nothing"],
)
@pytest.mark.usefixtures("filed_before")
def test_a_range_that_cannot_be_made_is_named_and_the_stop_lines_are_kept_all_the_same(
    home: Path,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    closes: list[float],
    said: str,
) -> None:
    """Too short a history, or an account at nothing, leaves no range and every stop line."""
    root = home / ROOT
    (root / kill_board.DEATH_LINES_FILE).unlink()
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, NAME)
    record = replace(RECORD, closes=closes, ticket_closes=closes)
    monkeypatch.setattr(judge_handoff, "_record", lambda *_: record)
    told = " ".join(judge_handoff.hand(home, _falling(), AFTER))
    board = kill_board.kept(root, NAME)
    assert board is not None and board.fall == kill_board.written(closes, DAY) == board.ticket
    assert (board.range is None) is bool(said)
    assert ("no predicted range could be made: " + said in told) is bool(said)
    assert ("60 sessions should make" in told) is not bool(said)
