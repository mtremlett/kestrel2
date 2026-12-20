"""The path check: one command asks each step, planted strategy to paper ticket, in order, and
names the first broken one (rungs-judge-path-check-end-to-end)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from lab import judge_board, judge_path

ROOT = Path(__file__).resolve().parents[2]
FIVE = {"name", "ok", "seconds", "why", "box"}
STEPS = judge_path.STEPS  #: the path's own steps, before any test spies on them
NAMES = [name for name, _, _ in STEPS]


def _spied(monkeypatch: pytest.MonkeyPatch, asked: list[str], *, real: bool) -> None:
    """Each step's own code (or, without `real`, an answer) behind a spy noting it was asked."""

    def spy(name: str, step: Any) -> Any:
        def asked_of(walk: judge_path.Walk) -> None:
            asked.append(name)
            if real:
                step(walk)

        return asked_of

    steps = tuple((name, spy(name, step), box) for name, step, box in STEPS)
    monkeypatch.setattr(judge_path, "STEPS", steps)


def _answer(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    """The command's one JSON answer, exit 0."""
    assert judge_path.main(["--json"]) == 0
    out = capsys.readouterr().out
    assert out.count("\n") == 1
    return dict(json.loads(out))


def test_the_path_check_asks_each_step_in_order_and_names_the_first_broken_one(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command prints one answer and exits 0: the steps asked in path order with their five
    parts, whole only when every step answers, else the first broken named with its box and none
    after it asked; a break planted in the board names the board, with its reason, alone."""
    ran = subprocess.run(  # noqa: S603 - our own interpreter and a fixed program
        [sys.executable, "-m", "lab.judge_path", "--json"],
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=False,
        timeout=120,
    )
    assert ran.returncode == 0 and ran.stdout.count("\n") == 1
    got = json.loads(ran.stdout)
    steps = got["steps"]
    assert [s["name"] for s in steps] == NAMES[: len(steps)]
    assert all(set(s) == FIVE and s["seconds"] >= 0 for s in steps)
    assert got["ok"] == (len(steps) == len(NAMES) and all(s["ok"] for s in steps))
    if not got["ok"]:
        *before, last = steps
        assert all(s["ok"] for s in before) and not last["ok"] and last["why"] and last["box"]
        assert got["first_broken"] == last["name"]

    asked: list[str] = []
    _spied(monkeypatch, asked, real=False)
    whole = _answer(capsys)
    assert whole["ok"] and whole["first_broken"] is None and asked == NAMES

    def planted_break(*_: Any, **__: Any) -> None:
        raise ValueError("planted break in the board")

    asked.clear()
    _spied(monkeypatch, asked, real=True)
    monkeypatch.setattr(judge_board, "extend", planted_break)
    red = _answer(capsys)
    assert not red["ok"] and red["first_broken"] == NAMES[0] and asked == NAMES[:1]
    assert len(red["steps"]) == 1 and "planted break in the board" in red["steps"][0]["why"]
    assert red["steps"][0]["box"] == judge_path.FILE_A_ROW


def test_on_main_the_board_never_asks_the_final_judge_and_its_box_owns_the_break(
    tmp_path: Path,
) -> None:
    """The board answers every rung of the planted strategy, then the hand-off to the final judge
    is the first break, owned by the open box that builds it."""
    got = judge_path.walk(tmp_path)
    board, final = got["steps"]
    assert board["ok"] and not final["ok"] and got["first_broken"] == final["name"]
    assert "never asks the final judge" in final["why"]
    assert final["box"] == "rungs-judge-board-gives-each-strategy-its-final-answer"


def test_once_the_board_asks_the_final_judge_the_answer_is_kept_and_counted_and_promotion_breaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the hand-off built, the final judge answers on the board's cells, the answer is kept
    and read by the A-GATE count, and promotion is the next break: it cannot name a board
    strategy (a name with a space is no rule of its plan line)."""
    monkeypatch.setattr(judge_path, "asks_the_final_judge", lambda _: True)
    got = judge_path.walk(tmp_path)
    assert [s["ok"] for s in got["steps"]] == [True, True, True, True, False]
    assert "promotion cannot name the board's strategy" in got["steps"][-1]["why"]
    assert (tmp_path / "judge" / "verdicts.jsonl").exists()


def test_the_ticket_is_made_by_the_desks_order_maker_and_never_sent(tmp_path: Path) -> None:
    """The planted strategy's biggest holding becomes a sized order with its stop, never sent."""
    judge_path.ticket(judge_path.planted(judge_path.Walk(tmp_path)))
    assert judge_path.asks_the_final_judge("from lab import judge_final")
    assert not judge_path.asks_the_final_judge("from lab import judge_costs")
