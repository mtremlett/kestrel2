"""The paper bench's door (his 22 Dec yes): data checks, a gain after plain costs, luck 2.0 and
market 1.5 put a strategy on paper at one share, UNPROVEN; every other rung is told, never
refusing."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from lab import judge_bench, judge_counted


def _rungs(**changed: Sequence[object]) -> dict[str, Sequence[object]]:
    """A kept answer of every landed rung (yes or no, figure, mark), luck and market under their
    own marks and over the bench's."""
    rungs: dict[str, Sequence[object]] = {n: [True, None, None] for n in judge_counted.landed()}
    rungs["luck"] = [False, 2.0, 3.16]
    rungs["market"] = [False, 1.5, 2.0]
    return rungs | changed


def test_the_bench_takes_a_strategy_on_its_data_gain_luck_and_market_and_tells_every_other_rung() -> (  # noqa: E501 - the check is named by the card
    None
):
    """Refused by five rungs at their own marks, it is on the bench with each told beside it; a
    failed data check, no gain, a low or a missing figure keeps it off, named; always UNPROVEN."""
    no = [False, 1.0, 3.16]
    told = _rungs(walk=no, survival=no, years=no, crash=[False, 0.25, 0.2])
    on = judge_bench.read(told, 0.4)
    assert on.on and on.why == ()
    assert on.label == "UNPROVEN"
    assert on.told == ("crash", "luck", "market", "survival", "walk", "years")
    for check in ("span", "alive", "command", "stress"):
        off = judge_bench.read(_rungs(**{check: [False, None, None]}), 0.4)
        assert (off.on, off.why, off.label) == (False, (check,), "UNPROVEN")
    for gain in (0.0, -0.1, None):
        assert judge_bench.read(_rungs(), gain).why == ("gain",)
    for figure in (1.99, None):
        assert judge_bench.read(_rungs(luck=[False, figure, 3.16]), 0.4).why == ("luck",)
    for figure in (1.49, None):
        low = judge_bench.read(_rungs(market=[False, figure, 2.0]), 0.4)
        assert (low.on, low.why) == (False, ("market",))


def test_what_the_door_was_told_is_kept_once_and_asked_again_of_the_newest_answer_alone(
    tmp_path: Path,
) -> None:
    """The size is the final judge's own, a bad years' half as it halved it; an answer the board
    has given since, with another rung's word, is not the one the door was asked of."""
    rungs = _rungs(years=[False, -0.5, 0.0])
    answer = {"verdict": "paper trial", "rungs": rungs, "ladder": "a mark"}
    said = {"verdict": "paper trial", "size": 0.25, "ladder": "a mark", "row": "a row"}
    for _ in range(2):
        seat = judge_bench.keep(tmp_path, "g1", rungs, 0.4, **said)
    assert seat.words() == "; paper bench: on, UNPROVEN"
    assert (tmp_path / judge_bench.SEATS).read_text("utf-8").count("\n") == 1
    again, row = judge_bench.kept(tmp_path, "g1", answer)
    assert (again, row["size"], row["row"]) == (seat, 0.25, "a row")
    for name, since in (("g1", answer | {"rungs": _rungs()}), ("g2", answer)):
        with pytest.raises(ValueError, match="has not asked the bench door of its newest answer"):
            judge_bench.kept(tmp_path, name, since)
    judge_bench.keep(tmp_path, "g1", rungs, -0.1, **said)
    again, _ = judge_bench.kept(tmp_path, "g1", answer)
    assert (again.on, again.words()) == (False, "; paper bench: off, by gain, UNPROVEN")
