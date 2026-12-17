"""One strategy's final answer from all its rungs (PLUMB 10b-0)."""

import pytest

from lab import judge, judge_final
from lab.judge_final import Said, Silent, Verdict, final
from lab.judge_planted import planted_market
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


def test_the_costs_rung_is_asked_of_the_strategys_own_book_and_not_of_its_probe() -> None:
    """A planted strategy whose edge outlives doubled costs passes; one that loses after them
    is refused: each read from the strategy's holdings."""
    assert all(judge_final.costs_of(planted_market(s, 1.0)).passed for s in range(5))
    assert not any(judge_final.costs_of(planted_market(s, -0.5)).passed for s in range(5))
    for seed in (0, 2):  # a gain at the desk's costs that doubled costs take away
        assert not judge_final.costs_of(planted_market(seed, 0.2)).passed


def test_the_final_answer_asks_the_market_and_walk_forward_rungs_of_the_strategys_own_book() -> (
    None
):
    """No edge: refused with the market rung named; a true edge: refused by neither; a rung left
    silent is a fault by name."""
    names = judge_final.STRATEGY_RUNGS
    none = judge_final.asked(planted_market(0, 0.0))
    got = final(names, none)
    assert got.verdict is Verdict.REFUSED and "market" in got.refused
    edge = judge_final.asked(planted_market(0, 1.5))
    assert final(names, edge) == (Verdict.PASSED, (), None)
    del edge["walk"]
    with pytest.raises(Silent, match="walk"):
        final(names, edge)
