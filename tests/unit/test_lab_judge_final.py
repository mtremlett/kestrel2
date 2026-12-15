"""One strategy's final answer from all its rungs (PLUMB 10b-0)."""

import pytest

from lab import judge, judge_final
from lab.judge_final import Said, Silent, Verdict, final
from lab.judge_rung import Rung
from lab.worlds import Plant

NAMES = ("costs", "luck", "years", "survival")


def _all(**over: Said) -> dict[str, Said]:
    base = {n: Said(True) for n in NAMES}
    base["luck"] = Said(True, 3.5, 3.16)
    base["survival"] = Said(True, size=0.25)
    return {**base, **over}


def test_one_strategy_gets_one_answer_with_its_reasons_and_size_and_a_silent_rung_is_a_fault() -> (
    None
):
    """Passed with its size; the paper trial for luck from 2 to its mark; refused naming each
    refusing rung; a silent rung a named fault; one planted market through every rung."""
    assert final(NAMES, _all()) == (Verdict.PASSED, (), 0.25)
    trial = final(NAMES, _all(luck=Said(False, 2.5, 3.16)))
    assert trial == (Verdict.PAPER_TRIAL, ("luck",), 0.25)
    low = final(NAMES, _all(luck=Said(False, 1.9, 3.16)))
    assert low.verdict is Verdict.REFUSED and low.refused == ("luck",)
    stopped = final(NAMES, _all(luck=Said(False, 4.0, 3.16)))
    assert stopped.verdict is Verdict.REFUSED  # too good: stopped, never a trial
    two = final(NAMES, _all(luck=Said(False, 2.5, 3.16), years=Said(False)))
    assert two == (Verdict.REFUSED, ("luck", "years"), 0.25)
    none = final(NAMES, _all(survival=Said(False)))
    assert none == (Verdict.REFUSED, ("survival",), None)
    silent = _all()
    del silent["years"]
    with pytest.raises(Silent, match="years"):
        final(NAMES, silent)
    rungs = tuple(p.rung for p in judge.PLACED)
    rungs += (Rung("survival", (), lambda _w, _m: True),)
    said = judge_final.through(judge.market(1, Plant(1.0)), rungs, 1)
    assert set(said) == {"costs", "luck", "survival"}
    assert said["luck"].figure is not None and said["survival"].size is not None
    got = final(said, said)
    assert got.verdict in (Verdict.PASSED, Verdict.PAPER_TRIAL, Verdict.REFUSED)
