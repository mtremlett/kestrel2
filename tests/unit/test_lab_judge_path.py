import json
from collections.abc import Callable
from pathlib import Path

import pytest

from lab import judge, judge_final, judge_path, judge_ticket
from lab import judge_board as jb


def test_the_path_check_asks_each_step_in_order_and_names_the_first_broken_one(
    tmp_path: Path,
) -> None:
    """The real path's steps stand in path order; a walk asks its steps in order, stops at the
    first broken one with its reason and owning box, asks nothing after it, and says one
    machine-readable answer: whole only when every step answers."""
    assert [s.name for s in judge_path.STEPS] == [
        "board",
        "final",
        "kept",
        "agate",
        "promotion",
        "ticket",
    ]
    asked: list[str] = []

    def answers(name: str) -> Callable[[Path], None]:
        def ask(_home: Path) -> None:
            asked.append(name)

        return ask

    def breaks(name: str) -> Callable[[Path], None]:
        def ask(_home: Path) -> None:
            asked.append(name)
            raise judge_path.Broken(f"{name}: planted break")

        return ask

    steps = (
        judge_path.Step("board", answers("board"), "rungs-a"),
        judge_path.Step("final", answers("final"), "rungs-b"),
        judge_path.Step("kept", breaks("kept"), "rungs-c"),
        judge_path.Step("agate", answers("agate"), "rungs-d"),
    )
    answer = judge_path.walk(steps, tmp_path)
    assert asked == ["board", "final", "kept"]
    assert not answer.whole and answer.broken == "kept"
    assert [r.name for r in answer.asked] == ["board", "final", "kept"]
    kept = answer.asked[2]
    assert (kept.answered, kept.why, kept.owner) == (False, "kept: planted break", "rungs-c")
    assert all(r.answered and r.why == "" and r.seconds >= 0 for r in answer.asked[:2])
    said = json.loads(judge_path.said(answer))
    assert (said["ok"], said["first_broken"]) == (False, "kept")
    assert [set(s) for s in said["steps"]] == [{"name", "ok", "seconds", "why", "box"}] * 3
    asked.clear()
    whole = judge_path.walk(steps[:2], tmp_path)
    assert whole.whole and whole.broken is None and asked == ["board", "final"]
    asked.clear()
    first = (judge_path.Step("board", breaks("board"), "rungs-a"), *steps[1:])
    early = judge_path.walk(first, tmp_path)
    assert asked == ["board"] and early.broken == "board"
    assert early.asked[0].why == "board: planted break"


@pytest.fixture
def given(monkeypatch: pytest.MonkeyPatch) -> None:
    """The board's rungs, each proved by test_lab_judge.py and its proof's tests, handed over."""
    monkeypatch.setattr(jb, "_up", lambda: jb.BOARD_RUNGS)


def test_every_rung_is_placed_so_the_path_keeps_no_list_of_rungs_still_to_come() -> None:
    """Every rung that owns a planted market is placed and asked by the door, so the path check
    keeps no list of rungs still to come: an always-empty list is dead code."""
    placed = {p.rung.name for p in judge.PLACED} | {s.name for s in judge.SIDED}
    assert set(judge.OWNER.values()) <= placed, set(judge.OWNER.values()) - placed
    assert not hasattr(judge_path, "TO_COME"), "every rung is placed: no list of rungs to come"


@pytest.mark.usefixtures("given")
def test_the_path_check_prints_its_answer_for_the_real_steps_and_ends_cleanly(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Run as a command on its planted market, the real path says one answer: with every rung on
    the board, none still to come, the planted strategy is passed and every real step answers, to
    its paper ticket; exit 0."""
    assert judge_path.main() == 0
    said = json.loads(capsys.readouterr().out)
    assert (said["ok"], said["first_broken"]) == (True, None), said
    assert [s["name"] for s in said["steps"]] == [s.name for s in judge_path.STEPS]
    assert all(s["ok"] and s["why"] == "" for s in said["steps"]), said


@pytest.mark.usefixtures("given")
def test_the_path_check_walks_a_strategy_the_board_passes_through_every_real_step_to_the_ticket(
    tmp_path: Path,
) -> None:
    """With no rung still to come, the planted strategy passes every rung the board asks; the
    final judge's answer on the board's row is passed, kept for the sealed prices and for its year
    opened, counted by the A-GATE, named by
    promotion, and made into its paper ticket, sending nothing."""
    answer = judge_path.walk(judge_path.STEPS, tmp_path)
    assert [r.name for r in answer.asked] == [s.name for s in judge_path.STEPS]
    assert all(r.answered for r in answer.asked[:-1]), answer.asked
    row = (tmp_path / judge_path.ROW).read_text(encoding="utf-8")
    assert row.count(" no (") == 0 and row.endswith(
        f"{jb.FINAL}{jb.PASSED}; judged {judge_path.JUDGED}"
    )
    kept = (tmp_path / judge_final.VERDICTS).read_text(encoding="utf-8").splitlines()
    assert [json.loads(k)["strategy"] for k in kept] == [judge_path.STRATEGY] * 2
    assert answer.whole, answer.asked
    assert (tmp_path / judge_ticket.TICKETS).read_text(encoding="utf-8").count("\n") == 1
