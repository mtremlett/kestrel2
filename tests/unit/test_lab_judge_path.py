import json
from collections.abc import Callable
from pathlib import Path

import pytest

from lab import judge, judge_final, judge_path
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


@pytest.mark.usefixtures("given")
def test_the_path_check_prints_its_answer_for_the_real_steps_and_ends_cleanly(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Run as a command on its planted market, the real path says one answer: the board judges
    the planted strategy, and the final judge's answer, read from the board's own row, waits on
    the rungs still to come, each owned by its open box; nothing after it is asked; exit 0."""
    assert judge_path.main() == 0
    said = json.loads(capsys.readouterr().out)
    assert (said["ok"], said["first_broken"]) == (False, "final")
    assert [s["name"] for s in said["steps"]] == ["board", "final"]
    assert said["steps"][0]["ok"] and said["steps"][0]["why"] == ""
    owed = [n for n in judge_path.TO_COME if n not in {r.name for r in jb.BOARD_RUNGS}]
    assert said["steps"][1]["why"].startswith(f"{judge_path.STRATEGY} has {jb.NONE_YET}")
    assert said["steps"][1]["box"] == ", ".join(judge_path.TO_COME[n] for n in owed)


@pytest.mark.usefixtures("given")
def test_the_path_check_walks_a_strategy_the_board_passes_through_every_real_step_to_the_ticket(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no rung still to come, the planted strategy passes every rung the board asks; the
    final judge's answer on the board's row is passed, kept once, counted by the A-GATE, named by
    promotion, and the ticket step names why no paper ticket is made, sending nothing."""
    to_come = set(judge_path.TO_COME)
    monkeypatch.setattr(judge, "OWNER", {w: n for w, n in judge.OWNER.items() if n not in to_come})
    monkeypatch.setattr(judge, "WRITTEN", tuple(r for r in judge.WRITTEN if r.name not in to_come))
    answer = judge_path.walk(judge_path.STEPS, tmp_path)
    assert [r.name for r in answer.asked] == [s.name for s in judge_path.STEPS]
    assert all(r.answered for r in answer.asked[:-1]), answer.asked
    row = (tmp_path / judge_path.ROW).read_text(encoding="utf-8")
    assert row.count(" no (") == 0 and row.endswith(
        f"{jb.FINAL}{jb.PASSED}; judged {judge_path.JUDGED}"
    )
    kept = (tmp_path / judge_final.VERDICTS).read_text(encoding="utf-8").splitlines()
    assert [json.loads(k)["strategy"] for k in kept] == [judge_path.STRATEGY]
    ticket = answer.asked[-1]
    assert (answer.broken, ticket.owner) == ("ticket", judge_path.FILE_A_ROW)
    assert ticket.why.startswith(f"the desk has no rule named {judge_path.STRATEGY}")
