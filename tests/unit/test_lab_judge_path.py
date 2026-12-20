import json
from collections.abc import Callable
from pathlib import Path

import pytest

from lab import judge_path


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
    assert (said["whole"], said["broken"]) == (False, "kept")
    assert [set(s) for s in said["steps"]] == [{"name", "answered", "seconds", "why", "owner"}] * 3
    asked.clear()
    whole = judge_path.walk(steps[:2], tmp_path)
    assert whole.whole and whole.broken is None and asked == ["board", "final"]
    asked.clear()
    first = (judge_path.Step("board", breaks("board"), "rungs-a"), *steps[1:])
    early = judge_path.walk(first, tmp_path)
    assert asked == ["board"] and early.broken == "board"
    assert early.asked[0].why == "board: planted break"


def test_the_path_check_prints_its_answer_for_the_real_steps_and_ends_cleanly(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Run as a command, the real path says one answer naming the first broken step, exit 0."""
    assert judge_path.main() == 0
    said = json.loads(capsys.readouterr().out)
    assert (said["whole"], said["broken"]) == (False, "board")
    assert said["steps"][0]["owner"] == "rungs-judge-path-check-whole-answer"
