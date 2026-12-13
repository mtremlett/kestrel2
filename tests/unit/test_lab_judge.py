"""The new ladder's door: no real prices while a planted answer is empty or wrong."""

from __future__ import annotations

import numpy as np
import pytest

from lab import judge
from lab.judge import PLANTED, Answer, Rung
from lab.worlds import World

MARKS = (("floor", 2e-4),)


def _yes(*_: object) -> bool:
    return True


def _no(*_: object) -> bool:
    return False


def _follows(world: World, marks: dict[str, float]) -> bool:
    r = world.returns
    return float((np.sign(r[:, :-1]) * r[:, 1:]).mean()) > marks["floor"]


FOLLOW = Rung("follow", MARKS, _follows)
RIGHT = (MARKS, {w: Answer(w.startswith("edge"), 1.0, 3) for w in PLANTED})
CALLS: list[str] = []  #: cleared by each test that reads it


def _real() -> str:
    CALLS.append("started")
    return "judged"


def _refused(rung: Rung, column: judge.Column | None, why: str) -> None:
    """The door shuts on a table with this fault, names it, and starts no real set."""
    with pytest.raises(ValueError, match=why):
        judge.go((rung,), {} if column is None else {rung.name: column}, _real)
    assert not CALLS


def test_no_set_of_real_prices_starts_while_one_planted_world_has_no_right_answer_yet() -> None:
    """PF06 a rung named but never run, or stubbed to a pass, is refused; PF07 an answer has no
    default; PF08 real prices never start while a column is empty, wrong or its marks moved."""
    CALLS.clear()
    _refused(FOLLOW, None, "follow: column empty")
    _refused(FOLLOW, (MARKS, {}), "column empty")
    _refused(FOLLOW._replace(judge=_yes), RIGHT, "none must refuse")
    wrong = (MARKS, {**RIGHT[1], "ride": Answer(True, 1.0, 3)})
    _refused(FOLLOW, wrong, "no usable answer for ride")
    _refused(FOLLOW, (MARKS, {"none": RIGHT[1]["none"]}), "no usable answer for edge-1.0")
    _refused(FOLLOW._replace(marks=(("floor", 1e-4),)), RIGHT, "marks moved")
    edges = {w: Answer(True, 1.0, 3) for w in PLANTED if w[0] == "e"}
    for bad in (Answer(False, 0.0, 3), Answer(False, float("nan"), 3), Answer(False, 1.0, 2)):
        stub = (MARKS, {**edges, "none": bad, "ride": RIGHT[1]["ride"]})
        _refused(FOLLOW._replace(judge=_yes), stub, "no usable answer for none")
    _refused(FOLLOW._replace(judge=_no), RIGHT, "edge-1.0 must pass")
    with pytest.raises(ValueError, match="no rung"):
        judge.go((), {}, _real)
    assert judge.go((FOLLOW,), {"follow": RIGHT}, _real) == "judged" and CALLS == ["started"]


def test_a_rung_opens_to_a_strategy_only_when_its_answers_are_right_and_never_reads_a_pass() -> (
    None
):
    """A strategy is shown the rungs whose answers are right, the rest counted as to come."""
    shut = Rung("shut", MARKS, _yes)
    row = judge.show("trend", (FOLLOW, shut), {"follow": RIGHT, "shut": RIGHT}, _yes)
    assert "{'follow': True}, 1 rungs still to come" in row and "pass" not in row.lower()
    changed: dict[str, judge.Column] = {
        "follow": (MARKS, {**RIGHT[1], "edge-0.4": Answer(False, 1.0, 3)})
    }
    assert "1 rungs still to come" in judge.show("trend", (FOLLOW,), changed, _yes)
