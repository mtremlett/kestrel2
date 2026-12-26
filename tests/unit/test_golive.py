"""The going-live answer: each thing short is named, a missing record is a no."""

from __future__ import annotations

from pathlib import Path

import pytest

from desk import golive
from desk.golive import Count

WHOLE: dict[str, list[str]] = {"trading": [], "messages": [], "prices": []}
DONE: dict[str, bool] = dict.fromkeys(golive.STILL_NEEDS, True)


def answer(a: Count, f: Count, faults: dict[str, list[str]]) -> golive.Answer:
    """The answer with all five M11 needs done."""
    return golive.answer(a, f, faults, DONE)


def test_going_live_may_be_considered_only_with_both_gates_whole_and_no_open_fault_each_short_one_named(  # noqa: E501 - the named check
    tmp_path: Path,
) -> None:
    assert not list(tmp_path.iterdir())
    whole = answer(Count(3, 3), Count(10, 10), WHOLE)
    assert whole.may_be_considered
    assert "go" not in whole.says().lower().replace("going", "")
    cases = {
        "A-GATE: 2 of 3": answer(Count(2, 3), Count(10, 10), WHOLE),
        "FIRST-LIGHT: 9 of 10": answer(Count(3, 3), Count(9, 10), WHOLE),
        "messages fault open: telegram down": answer(
            Count(3, 3), Count(10, 10), {**WHOLE, "messages": ["telegram down"]}
        ),
        "A-GATE: no record": answer(Count(None, 3), Count(10, 10), WHOLE),
        "FIRST-LIGHT: no record": answer(Count(3, 3), Count(None, 10), WHOLE),
        "prices faults: no record": answer(
            Count(3, 3), Count(10, 10), {"trading": [], "messages": []}
        ),
    }
    for named, got in cases.items():
        assert not got.may_be_considered
        assert got.short == (named,)
        assert named in got.says()
    assert len(answer(Count(0, 3), Count(0, 10), {}).short) == 5
    assert len(golive.answer(Count(0, 3), Count(0, 10), {}, {}).short) == 10
    with pytest.raises(AttributeError):
        whole.short = ()  # type: ignore[misc]
