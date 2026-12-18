"""The verdict of one cell (`lab/verdict.py`): the one rule reads the folds and the market, a
step of units is refused before any rung, a line too young is its own label, and nothing goes
forward while a rung is unrun."""

from __future__ import annotations

import json
import random
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_lab_ladder import (  # noqa: F401 - used by name
    EDGE,
    ISF,
    NOISE,
    ROOM,
    VUSA,
    _door,
    _rows,
    _set,
    eased_off,
)
from test_lab_reproduce import AT_CLOSE, _figure
from test_lab_reproduce import _bars as _author
from test_lab_rung import AAPL, FREE
from test_lab_rung_regimes import CUT, KEY, _priced

from desk.command import CAPITAL
from desk.store import Bar
from lab import (
    deflated,
    ladder,
    ladder_parts,
    market,
    plateau,
    reproduce,
    rung,
    rung_ci,
    rung_regimes,
    shuffle,
    verdict,
)
from lab.cell import Cell, Key, Trade
from lab.folds import Pooled
from lab.reproduce import Fill
from lab.rung import Answer, Priced, Rates

#: the off ladder's cells, asked for by name
OFF = pytest.mark.usefixtures("eased_off")
CELL = Cell("breakout_20_10", VUSA, EDGE[0].day, ladder.END)


def _judge(
    bars: Sequence[Bar] = EDGE, pounds: Rates | None = None, sour: bool = False
) -> dict[str, Any]:
    """The cell's verdict with the folds of its rule, the one line pooled; `sour` has the
    worst year fail."""
    pooled = verdict.pool([(CELL, EDGE)], {})
    if sour:
        pooled = replace(pooled, years=(replace(pooled.years[0], answer=Answer.FAIL),))
    (one,) = deflated.judge([verdict.ready(CELL, bars, pounds or {}, ())], 5)  #: its family's
    return verdict.judge(
        CELL, bars, ISF, NOISE, pounds or {}, 6, (), lambda: pooled, None, None, one
    )


@pytest.mark.parametrize("rung_failing", ["folds", "market"])
@OFF
def test_a_cell_failing_only_one_rung_is_not_a_pass(
    monkeypatch: pytest.MonkeyPatch, rung_failing: str
) -> None:
    real = market.judge
    if rung_failing == "market":
        monkeypatch.setattr(
            market, "judge", lambda *a: replace(real(*a), answer=Answer.FAIL, line=None)
        )
    sour = rung_failing == "folds"
    rungs = _judge(sour=sour)["rungs"]
    others = {name: answer for name, (answer, _) in rungs.items() if name != rung_failing}
    assert rungs[rung_failing][0] == "FAIL" and others["first"] == "PASS"
    #: a soft market FAIL never leaks into the shuffle; the fixture's THIN folds decide
    said = {"folds": "FAIL", "market": "THIN"}[rung_failing]
    assert _judge(sour=sour)["every"] is False and _judge(sour=sour)["answer"] == said


def test_a_luck_fail_alone_never_holds_a_cell_back() -> None:
    #: L18: the luck rung is reported only, the deflated Sharpe the gate (R-RUNGS-36)
    passed = dict.fromkeys([*deflated.NAMED, "stress"], (Answer.PASS, "why"))
    assert verdict.every(passed | {"luck": (Answer.FAIL, "why")})
    assert not verdict.every(passed | {"stress": (Answer.FAIL, "why")})


def test_a_step_of_units_is_refused_unless_the_master_names_it() -> None:
    day = EDGE[300].day
    up = Decimal("1.27")
    stepped = [
        bar
        if bar.day < day
        else Bar(bar.day, bar.open * up, bar.high * up, bar.low * up, bar.close * up, bar.volume)
        for bar in EDGE
    ]
    pounds = {bar.day: Decimal("0.79") for bar in EDGE}
    with pytest.raises(verdict.UnitStep, match=str(day)):
        _judge(stepped, pounds)
    named = replace(VUSA, real_moves=frozenset({(day, stepped[300].close)}))
    verdict._unstepped(named, stepped, pounds)
    verdict._unstepped(VUSA, EDGE, pounds)
    #: the same rise made inside the session, from an open at the close before: a real move, not
    #: units (the blind review, R-RUNNER-40: 251 London lines refused, most for a crash day)
    rose = replace(EDGE[300], open=EDGE[299].close, low=EDGE[299].close, close=stepped[300].close)
    verdict._unstepped(VUSA, [*EDGE[:300], replace(rose, high=rose.close)], pounds)


def test_nothing_goes_forward_while_a_rung_is_unrun_and_the_table_says_cells_beside_trials(
    tmp_path: Path,
) -> None:
    passed = {"first": ["PASS", "passed"]}
    row = {"cell": ["breakout_20_10", "VUSA", "LSE"], "trials": 3, "answer": "PASS", "every": True}
    row |= {"rungs": passed, "unrun": {"regime": "the weather is not built"}}
    row |= {"holding": "+1.00% strategy, +0.50% holding ISF, +0.50% difference"}
    assert not verdict.goes(row) and verdict.goes(row | {"unrun": {}})
    assert not verdict.goes({k: v for k, v in row.items() if k != "unrun"}), "unsaid is not none"
    table = verdict.write_table(
        tmp_path, "T", "Does it earn?", [row], ["breakout_20_10"], 3, (7, 11)
    )
    md = table.read_text(encoding="utf-8")
    assert (
        "\nrungs built: 7 of 11\n" in md
        and ": 0 of 1 lines go forward" in md
        and md.rstrip().endswith("| no |")
    )
    assert "| holding |" in md and "+0.50% holding ISF, +0.50% difference |" in md
    assert "Does it earn? Cells: 1. Each is judged against 3 trials" in md
    data = json.loads(table.with_suffix(".json").read_text(encoding="utf-8"))
    assert (data["cells"], data["trials"], data["rules"][0]["passed"]) == (1, 3, False)
    assert (data["rungs_built"], data["rungs"]) == (7, 11)


def test_the_table_s_path_never_holds_a_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[str, bool]] = []
    swap = Path.replace

    def spy(self: Path, target: Any) -> Path:
        seen.append((Path(target).name, Path(target).exists()))
        assert self.read_text(encoding="utf-8")
        return swap(self, target)

    monkeypatch.setattr(Path, "replace", spy)
    verdict.write_table(tmp_path, "T", "Does it earn?", [], [], 0, (0, 1))
    names = [("T.json", False), ("T.pooled.json", False), ("T.md", False)]
    assert seen == names, "content appears only by the replace"
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "T.json",
        "T.md",
        "T.pooled.json",
    ], "no .tmp left"


@OFF
def test_every_judged_cell_says_what_simply_holding_its_market_made() -> None:
    said = _judge()["holding"]
    assert "% strategy, " in said and " holding ISF, " in said and said.endswith(" difference")


def test_a_cell_whose_window_holds_too_few_bars_is_too_young_however_long_its_line() -> None:
    """A young line, or a long line's late window (survivorship's late start), has made no trade
    yet: TOO YOUNG, never a FAULT; a full window on the same line is judged as before."""
    with pytest.raises(verdict.TooYoung, match="waits on 452"):
        _judge(EDGE[:100])
    late = Cell(CELL.strategy, VUSA, ladder.END - timedelta(weeks=8), ladder.END)
    with pytest.raises(verdict.TooYoung, match="57 bars in its window"):
        verdict.ready(late, EDGE, {}, ())
    assert verdict.ready(CELL, EDGE, {}, ()).trades
    assert not issubclass(verdict.TooYoung, ArithmeticError)


def test_resampled_drawdowns_are_parts_of_the_capital_and_drawn_the_same_again() -> None:
    #: +5% and -5% of the capital drawn twice: a fall of 0, 5, 5 or 10% of it
    both = [CAPITAL / 20, -CAPITAL / 20]
    assert verdict.drawdowns(both, "a trial") == {"median": 0.05, "p95": 0.1}
    assert verdict.drawdowns(both, "a trial") == verdict.drawdowns(both, "a trial")
    assert verdict.drawdowns([-CAPITAL / 10], "x") == {"median": 0.1, "p95": 0.1}


@OFF
def test_folds_that_cannot_be_run_are_a_fault_with_their_reason_and_the_rest_stand() -> None:
    def short() -> Pooled:
        raise ValueError("no 5 whole years of history to fold")

    done = verdict.judge(CELL, EDGE, ISF, NOISE, {}, 6, (), short, None, None, None)
    assert done["rungs"]["folds"] == [
        "FAULT",
        "the folds could not be run: no 5 whole years of history to fold",
    ]
    assert done["rungs"]["first"][0] == "PASS" and done["answer"] == "FAULT"


@OFF
def test_a_market_with_a_missing_day_is_a_fault_in_its_own_words() -> None:
    #: the blind re-review (R-RUNNER-188): the market rung's FAULT was given the first rung's words
    held = [*NOISE[:2000], *NOISE[2001:]]
    answer, why = verdict.judge(
        CELL, EDGE, ISF, held, {}, 6, (), lambda: verdict.pool([], {}), None, None, None
    )["rungs"]["market"]
    assert answer == "FAULT" and f"has no bar on {NOISE[2000].day}" in why, why


@OFF
def test_a_cell_is_judged_among_its_rules_own_lines_else_charged_the_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pooled = verdict.pool([(CELL, EDGE)], {})
    (among,) = deflated.judge([verdict.ready(CELL, EDGE, {}, ())], 4)  #: L18: the rule's own lines
    for eased in (False, True):
        monkeypatch.setattr(verdict, "EASED", eased)
        lines = verdict.judge(
            CELL, EDGE, ISF, NOISE, {}, 63920, (), lambda: pooled, None, None, among
        )
        assert "times 5 trials" in lines["rungs"]["luck"][1], "judged among its lines"
    #: O314: no look while EASED is refused, never the whole register charged in the family's name
    with pytest.raises(ValueError, match="no look among the breakout_20_10 family"):
        verdict.judge(CELL, EDGE, ISF, NOISE, {}, 63920, (), lambda: pooled, None, None, None)
    monkeypatch.setattr(verdict, "EASED", False)
    alone = verdict.judge(CELL, EDGE, ISF, NOISE, {}, 63920, (), lambda: pooled, None, None, None)
    assert "63920 trials" in alone["rungs"]["luck"][1] and "family" not in alone["rungs"]["luck"][1]


@pytest.mark.parametrize("path", ["whole", "sour folds", "missing market day"])
@OFF
def test_every_path_through_the_judge_answers_every_rung_in_its_own_words(path: str) -> None:
    #: the mechanism of R-RUNNER-193: four fixes in a row were each a path through `judge` no test
    #: walked; on every path each rung answers, and no non-PASS rung borrows another's reason
    held = [*NOISE[:2000], *NOISE[2001:]] if path == "missing market day" else NOISE
    pooled = verdict.pool([(CELL, EDGE)], {})
    if path == "sour folds":
        pooled = replace(pooled, years=(replace(pooled.years[0], answer=Answer.FAIL),))
    rungs = verdict.judge(CELL, EDGE, ISF, held, {}, 6, (), lambda: pooled, None, None, None)[
        "rungs"
    ]
    assert {"first", "folds", "market", "stress"} <= set(rungs)
    whys = {name: why for name, (_, why) in rungs.items()}
    assert all(whys.values()) and len(set(whys.values())) == len(whys), whys


@pytest.mark.parametrize("eased", [False, True])
def test_the_scorecard_grades_every_rung_after_a_soft_fail_and_stops_at_a_negative_mean(
    monkeypatch: pytest.MonkeyPatch, eased: bool
) -> None:
    ran: list[int] = []

    def share(*_: object) -> float:
        ran.append(1)
        return 0.0

    monkeypatch.setattr(shuffle, "share", share)
    monkeypatch.setattr(verdict, "EASED", eased)
    first = verdict.ready(CELL, EDGE, {}, ())
    pooled = verdict.pool([(CELL, EDGE)], {})

    def judged(t: str) -> dict[str, Any]:
        failed = replace(first, answer=Answer.FAIL, t=Decimal(t))
        monkeypatch.setattr(verdict, "ready", lambda *_: failed)  #: planted, and run again
        (one,) = deflated.judge([failed], 5)
        return verdict.judge(CELL, EDGE, ISF, NOISE, {}, 6, (), lambda: pooled, failed, None, one)

    soft = judged("1.5")  #: failing only the confidence interval, its mean above nothing
    assert soft["rungs"]["first"][0] == "FAIL" and soft["answer"] == "FAIL"
    assert not ran and list(soft["rungs"]) == ["first"] and soft["every"] is False, "stopped"
    assert set(soft["unrun"]) == set(verdict.LATER), "the first's FAIL runs no later rung"
    hard = judged("-0.5")  #: a negative mean: stops at once
    assert list(hard["rungs"]) == ["first"] and hard["answer"] == "FAIL"


@pytest.mark.parametrize("eased", [False, True])
def test_a_basket_at_one_standard_error_incubates_and_over_the_stress_limit_never_does(
    monkeypatch: pytest.MonkeyPatch, eased: bool
) -> None:
    monkeypatch.setattr(verdict, "EASED", eased)
    first = verdict.ready(CELL, EDGE, {}, ())

    def said(
        t: str,
        ladders: Answer,
        stress: Answer = Answer.PASS,
        retail: Answer | None = None,
        yearly: float = 1.0,
    ) -> str:
        made = replace(first, answer=ladders, t=Decimal(t))
        rungs = {"first": ladders} | ({} if retail is None else {"retail": retail})
        return verdict.basket_answer(made, rungs, stress, yearly)

    #: a graded rung failed is never a PASS and, eased, no hard fail (easing 6): INCUBATE; one
    #: faulted is a fault in the test, said as one
    assert said("2.1", Answer.PASS, retail=Answer.FAIL) == ("INCUBATE" if eased else "FAIL")
    assert said("1.0", Answer.FAIL, retail=Answer.FAIL) == ("INCUBATE" if eased else "FAIL")
    assert said("2.1", Answer.PASS, retail=Answer.FAULT) == "FAULT"
    assert said("1.0", Answer.FAIL, retail=Answer.FAULT) == ("FAULT" if eased else "FAIL")
    assert said("2.1", Answer.PASS, retail=Answer.DOUBT) == "PASS"  #: WEAK, within MAX_WEAK
    #: the one rule, never a judge of its own: off, a gate short of PASS is the answer; eased it
    #: is graded (`test_the_scorecard_hard_fails_only_as_registered`); a soft rung's FAULT comes
    #: before the scorecard, and a yearly Sharpe over SHARPE_STOP is a hard stop
    made = replace(first, answer=Answer.PASS, t=Decimal("2.1"))
    doubted = {"first": Answer.PASS, "deflated": Answer.DOUBT}
    graded = "INCUBATE" if eased else "DOUBT"
    assert verdict.basket_answer(made, doubted, Answer.PASS, 1.0) == graded
    assert said("2.1", Answer.PASS, yearly=2.5) == "STOP"
    assert said("2.1", Answer.PASS, retail=Answer.FAULT, yearly=2.5) == "FAULT"
    assert said("2.1", Answer.PASS, Answer.FAIL) == "FAIL"  #: stress is a soft rung
    assert said("1.0", Answer.FAIL, yearly=2.5) == ("STOP" if eased else "FAIL")
    assert verdict.gates({"first": (Answer.PASS, ""), "retail": (Answer.THIN, "")})

    assert said("0.9", Answer.FAIL) == "FAIL"
    assert said("1.0", Answer.FAIL) == ("INCUBATE" if eased else "FAIL")
    assert said("2.1", Answer.PASS) == "PASS"  #: the ladder's own answer, never demoted
    for over in (Answer.FAIL, Answer.THIN, Answer.FAULT):  #: stress over its limit or untested
        assert said("1.5", Answer.FAIL, over) == "FAIL"
    assert said("1.5", Answer.THIN) == "THIN"  #: too few trades says nothing


def _said(rungs: Mapping[str, tuple[Answer, str]]) -> dict[str, Answer]:
    """Each rung's answer, its reason dropped: the one rule's input."""
    return {name: said for name, (said, _) in rungs.items()}


@OFF
def test_one_weak_soft_rung_no_longer_kills_a_cell_and_one_failed_hard_gate_always_does(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    passes = dict.fromkeys(verdict.HARD + verdict.SOFT, Answer.PASS)
    said = verdict.one_answer
    assert said(passes | {"regime": Answer.DOUBT, "market": Answer.THIN}, 1.0) == "PASS"
    assert said(passes | dict.fromkeys(verdict.SOFT, Answer.DOUBT), 1.0) == "FAIL", "over MAX_WEAK"
    for soft in verdict.SOFT:
        assert said(passes | {soft: Answer.FAIL}, 1.0) == "FAIL", soft
    for gate in verdict.HARD:
        assert said(passes | {gate: Answer.FAIL}, 1.0) == "FAIL", gate
    assert said(passes | {"first": Answer.THIN}, 1.0) == "THIN" and said(passes, 2.5) == "STOP"
    assert said({name: a for name, a in passes.items() if name != "shuffle"}, 1.0) is None
    assert said(passes | {"stress": Answer.FAULT}, 1.0) == "FAULT", "a fault in the test"
    assert said(passes | {"stress": Answer.FAULT, "folds": Answer.THIN}, 1.0) == "THIN"
    weak = dict.fromkeys(verdict.HARD + verdict.SOFT + ("luck",), (Answer.PASS, "")) | {
        "regime": (Answer.DOUBT, ""),
        "luck": (Answer.FAIL, ""),
    }
    assert verdict.gates(weak | {"regimes": (Answer.THIN, "")}), "the declared regime rung: soft"
    assert verdict.gates(weak | {"fit": (Answer.DOUBT, "")}), "fit with the book (#2233): soft"
    assert not verdict.gates(weak | {"fit": (Answer.FAIL, "")}), "its FAIL still holds a cell"
    for no in ({"regimes": weak["luck"]}, {"stress": weak["luck"]}, {"costs": weak["regime"]}):
        assert not verdict.gates(weak | no), "a soft FAIL, or any hard rung short, holds a cell"
    monkeypatch.setattr(shuffle, "share", lambda *_: 0.0)  #: a WEAK market never skips it
    ran = verdict.shuffled(
        CELL, EDGE, ROOM, {}, weak | {"market": weak["regime"], "yearly": weak["first"]}, ()
    )
    assert ran is not None and ran[0] is Answer.PASS, "no lowest of NAMED before the shuffle"
    stopped = weak | {"folds": (Answer.FAULT, ""), "stress": (Answer.FAIL, "")}
    assert verdict.answered(_said(stopped), 1.0, stop=True) == "FAULT", "a FAULT is no FAIL"
    #: I7: a line stopped at stress answers by the one rule: a soft FAULT first, then the
    #: scorecard with its yearly stop, never PASS; a hard gate short of PASS before all
    at_stress = _said(weak | {"stress": (Answer.FAIL, "")})
    assert verdict.answered(at_stress | {"market": Answer.FAULT}, 1.0, stop=True) == "FAULT"
    assert verdict.answered(at_stress, 2.5, stop=True) == "STOP"
    assert verdict.answered(at_stress, 1.0, stop=True) == "FAIL"
    assert verdict.answered({"first": Answer.PASS}, 1.0, stop=True) == "FAIL", "reproduce failed"
    assert verdict.answered({"first": Answer.THIN}, 2.5, stop=True) == "THIN"
    monkeypatch.setattr(verdict, "one_answer", lambda *_: "WIRED")
    assert _judge()["answer"] == "WIRED", "judge answers by the one rule"


def test_a_one_window_edge_is_a_weak_the_scorecard_counts_never_one_counted_nowhere() -> None:
    #: O314 (#3477's review): an edge in the first window, the second too thin to say, is the
    #: two-windows rung's WEAK; `gates` leaves a WEAK to the scorecard, so the scorecard counts it
    #: (SCORED, MAX_WEAK) like the weather rung's: a third WEAK fails the one rule
    rng = random.Random(5)  # noqa: S311 - a repeatable test sample, not a secret
    split = rung_regimes.apart(KEY, _priced(rng, 1.0, 40, 10), CUT)
    assert (split.first.answer, split.second.answer, split.answer) == (
        Answer.PASS,
        Answer.THIN,
        Answer.THIN,
    )
    two = dict.fromkeys(verdict.HARD + verdict.SCORED, (Answer.PASS, "")) | {
        "market": (Answer.THIN, ""),
        "regime": (Answer.DOUBT, ""),
    }
    rungs = two | {rung_regimes.RUNG.name: (split.answer, "")}
    assert verdict.answered(_said(two), 1.0) == "PASS" and verdict.gates(rungs)
    assert verdict.answered(_said(rungs), 1.0) == "FAIL", "the third WEAK, over MAX_WEAK"


def test_the_scorecard_hard_fails_only_as_registered(monkeypatch: pytest.MonkeyPatch) -> None:
    #: R-RUNNER-225 easing 6, one written rule: HARD_FAILS is the registration, the only rungs
    #: whose FAIL stops a line or fails its rule; every other rung is graded and reported
    assert verdict.EASED and verdict.HARD_FAILS == ("first", "reproduce", "stress")
    made = replace(verdict.ready(CELL, EDGE, {}, ()), answer=Answer.PASS, t=Decimal("2.5"))
    won = dict.fromkeys(("first", "luck", "deflated", "yearly", "retail"), Answer.PASS)
    assert verdict.basket_answer(made, won, Answer.PASS, 1.0) == "PASS"
    #: a positive after-cost mean and a rung short: graded, never a hard fail, never a PASS
    for short in ({"deflated": Answer.FAIL}, {"deflated": Answer.DOUBT}, {"retail": Answer.FAIL}):
        assert verdict.basket_answer(made, won | short, Answer.PASS, 1.0) == "INCUBATE", short
    for kept in ({"luck": Answer.FAIL}, {"retail": Answer.DOUBT}):  #: reported; WEAK in MAX_WEAK
        assert verdict.basket_answer(made, won | kept, Answer.PASS, 1.0) == "PASS", kept
    weak = won | {"retail": Answer.DOUBT, "deflated": Answer.FAIL}
    assert verdict.basket_answer(made, weak, Answer.PASS, 1.0) == "INCUBATE", "never a PASS"
    assert verdict.basket_answer(made, weak, Answer.FAIL, 1.0) == "FAIL", "stress over its limit"
    lost = replace(made, answer=Answer.FAIL, t=Decimal("-0.5"))
    assert verdict.basket_answer(lost, won | {"first": Answer.FAIL}, Answer.PASS, 1.0) == "FAIL"
    fail = (Answer.FAIL, "")
    names = (*verdict.HARD, *verdict.SOFT, "reproduce", "luck", "yearly", "plateau")
    passes = dict.fromkeys(names, (Answer.PASS, ""))
    for name in names:  #: every rung failed in turn, the first on a negative after-cost mean
        assert verdict.stops(passes | {name: fail}, Decimal("-0.5")) is (name in verdict.HARD_FAILS)
    for above in (Decimal("1.5"), Decimal(0), None):  #: a mean not under nothing is graded
        assert not verdict.stops(passes | {"first": fail}, above), above
    for under in (Answer.THIN, Answer.DOUBT, Answer.FAULT):  #: only a FAIL is a hard fail
        assert not verdict.stops(dict.fromkeys(names, (under, "")), Decimal(-1)), under
    #: through the judge: folds, the market and the shuffle all failed stop nothing, every rung
    #: is run and reported, and the cell is no PASS (the narrowing); a registered hard fail stops
    real = market.judge
    monkeypatch.setattr(market, "judge", lambda *a: replace(real(*a), answer=Answer.FAIL))
    monkeypatch.setattr(shuffle, "share", lambda *_: 1.0)
    graded = _judge(sour=True)
    assert [graded["rungs"][name][0] for name in ("folds", "market", "shuffle")] == ["FAIL"] * 3
    assert {"regime", "stress", "plateau"} <= set(graded["rungs"]), "none stopped the line"
    assert graded["answer"] == "FAIL" and graded["every"] is False
    monkeypatch.setattr(verdict, "stress_answer", lambda *_: (Answer.FAIL, "over the limit"))
    stopped = _judge()
    assert "shuffle" not in stopped["rungs"] and stopped["every"] is False
    assert stopped["answer"] == "THIN", "the one rule's answer: the fixture's thin folds, no PASS"
    monkeypatch.setattr(verdict, "stops", lambda *_: False)
    assert "shuffle" in _judge()["rungs"], "the judge stops a line by the one written rule"


def test_a_cell_failing_a_later_rung_asks_no_plateau(monkeypatch: pytest.MonkeyPatch) -> None:
    """O406: a ranged rule's plateau runs its variants only for a cell no other rung failed, as a
    failed cell is no PASS whatever its plateau: its FAIL kept, the plateau said unrun. A stress
    FAIL stops the line before it; a graded FAIL (the sour folds) leaves it unasked alike."""
    asked: list[str] = []

    def built(rule: str, *_: object) -> plateau.Surface:
        asked.append(rule)
        raise ValueError("asked")

    monkeypatch.setattr(plateau, "at", built)
    monkeypatch.setattr(plateau, "of", lambda *_: plateau.Surface((), {}, ()))
    graded = _judge(sour=True)
    assert graded["answer"] == "FAIL" and "plateau" in graded["unrun"] and not asked, graded
    assert graded["every"] is False, "a cell short of a PASS is never promoted, plateau unrun"
    with monkeypatch.context() as passing:  #: a cell no other rung failed builds its plateau,
        passing.setattr(verdict, "_folded", lambda *_: (Answer.PASS, "won"))  #: and its FAULT
        passing.setattr(verdict, "_weathered", lambda *_: (Answer.PASS, "won"))  #: denies it
        won = _judge()
        assert won["rungs"]["plateau"][0] == "FAULT" and asked == [CELL.strategy], won
        assert won["answer"] == "PASS" and won["every"] is False, "no promotion past the plateau"
        said = {name: Answer[a] for name, (a, _) in won["rungs"].items()}  #: its FAULT among
        assert verdict.one_answer(said, None) == "PASS", "the plateau is no input of the answer"
        passing.setattr(verdict, "scorecard", lambda *_: "DOUBT")  #: every rung gates, no PASS
        short = _judge()  #: (the yearly under the bills alike): its plateau unrun, never promoted
        kept = {name: (Answer[a], why) for name, (a, why) in short["rungs"].items()}
        assert verdict.gates(kept) and short["answer"] == "DOUBT" and len(asked) == 1, short
        assert "plateau" in short["unrun"] and short["every"] is False, "promoted, plateau unrun"
        passing.setattr(verdict, "shuffled", lambda *_: None)  #: every rung passed, no answer:
        none = _judge()  #: its plateau unrun, and never promoted
        assert "answer" not in none and "plateau" in none["unrun"] and none["every"] is False
    monkeypatch.setattr(plateau, "of", lambda *_: plateau.Fixed("none", {}))  #: FIXED: judged
    assert _judge(sour=True)["rungs"]["plateau"][0] == "FAULT" and len(asked) == 2, "a failed cell"
    monkeypatch.setattr(verdict, "stress_answer", lambda *_: (Answer.FAIL, "over the limit"))
    stopped = _judge(sour=True)
    assert stopped["answer"] == "FAIL" and "plateau" not in stopped["rungs"] and len(asked) == 2


def test_a_rule_earning_under_the_bills_is_never_a_pass_at_rung_three(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R-MONEY-65, R-RUNGS-67: sixty trades each held a year, earning 3% to 5% after costs, clear
    of nothing but short of the bills' 6% a year: the ladder's rung 3, judged with the bills line's
    months, is never PASS; at 1% a year it passes. A month the bills line lacks is the cell's named
    gap (`ladder_parts.FAILED`), never taken as nothing earned."""
    buy, sale = date(2001, 1, 1), date(2002, 1, 1)
    c = Cell("breakout_20_10", AAPL, buy, sale)
    gains = (Decimal(103 + n % 3) for n in range(60))
    priced = (Priced(Trade(buy, sale), 1, Decimal(100), g, FREE, (buy, sale), None) for g in gains)
    first = rung.verdict(Key(c, "code", "AAPL"), tuple(priced))
    monkeypatch.setattr(rung_ci, "bootstrap", lambda *_: rung_ci.Redrawn(0, None, Answer.THIN))
    assert rung_ci.RUNG.judge(first)[0] is Answer.PASS  #: clear of nothing
    pool = verdict.Pool([], {c: first}, "", False, frozenset(), {})
    judged = {"trades": 60, "rungs": {}, "unrun": {}, "every": True}

    def ci(rate: int, lacked: int = 0) -> list[str]:
        bills = {date(2001, m, 1): Decimal(rate) for m in range(1, 13) if m != lacked}
        said = ladder_parts._declared(judged, pool, c, (), {}, (), ((rung_ci.RUNG,), ()), bills)
        return list(said["rungs"]["ci"])

    assert ci(6)[0] == "FAIL" and "beyond the bills" in ci(6)[1], ci(6)
    assert ci(1)[0] == "PASS"
    with pytest.raises(ladder_parts.FAILED, match="no rate for December 2001"):
        ci(1, lacked=12)


def _book(rng: random.Random, sharpe: float) -> list[tuple[date, float]]:
    """Twenty-five years of 252 daily gains at a yearly Sharpe."""
    drift = sharpe / 252**0.5
    return [
        (date(2000 + y, 1, 1) + timedelta(days=int(i * 1.4)), rng.gauss(drift, 1))
        for y in range(25)
        for i in range(252)
    ]


def test_the_five_checks_give_one_answer_and_a_sixth_is_refused() -> None:
    rng = random.Random(7)  # noqa: S311 - a repeatable test sample, not a secret
    passed = [
        verdict.luck_answer(b, 1) is verdict.years_answer(b) is Answer.PASS
        for b in (_book(rng, 1.5) for _ in range(20))
    ]
    assert sum(passed) >= 18
    assert not any(
        verdict.luck_answer(b, 1) is Answer.PASS for b in (_book(rng, 0.0) for _ in range(20))
    )
    five = dict.fromkeys(verdict.FIVE, Answer.PASS)
    assert verdict.five_checks(five, 1.0) == "PASS"
    assert verdict.five_checks({**five, "luck": Answer.DOUBT}, 1.0) == "INCUBATE"
    for name in verdict.FIVE:
        for bad in (Answer.FAIL, Answer.THIN, Answer.FAULT):
            assert verdict.five_checks({**five, name: bad}, 1.0) == "FAIL"
    assert verdict.five_checks(five, verdict.SHARPE_STOP + 1) == "FAIL"
    assert verdict.five_checks(five, 1.0, reproduced=False) == "FAIL"
    with pytest.raises(ValueError, match="five checks"):
        verdict.five_checks({**five, "sixth": Answer.PASS}, 1.0)
    book = _book(rng, 0.0)
    assert verdict.luck_bar(10_000) > verdict.luck_bar(1) == verdict.LUCK_T
    assert verdict.years_answer(book[-1000:]) is Answer.THIN


@OFF
def test_a_pooled_line_is_asked_no_folds_weather_shuffle_or_plateau() -> None:
    def never() -> Pooled:
        raise AssertionError("the pool is not read for a pooled line")

    (one,) = deflated.judge([verdict.ready(CELL, EDGE, {}, ())], 5)
    told = verdict.judge(CELL, EDGE, ISF, NOISE, {}, 6, (), never, None, None, one, None, True)
    assert told["unrun"] == dict.fromkeys(verdict.POOL_ASKS, "not asked: the pool is judged")
    assert (
        not set(verdict.POOL_ASKS) & set(told["rungs"])
        and told["every"] is False
        and "answer" not in told
    )
    assert {"first", "stress"} <= set(told["rungs"]), "the first rung and stress stay"
    assert set(verdict.POOL_ASKS) <= set(_judge()["rungs"]), "untold, nothing moves"


@pytest.mark.usefixtures("eased_off")
def test_a_rule_whose_figure_misses_its_authors_is_judged_on_every_rung_with_a_doubt_reproduce_and_never_promoted(  # noqa: E501
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(reproduce, "FIGURES", (_figure(Fill.NEXT_OPEN, *AT_CLOSE),))
    ladder.run(tmp_path, _door({VUSA: _author(), ISF: EDGE}), {}, _set(ISF))
    (row,) = _rows(tmp_path)
    answer, why = row["rungs"]["reproduce"]
    assert answer == "DOUBT" and "not reproduced" in why and "missed by" in why
    assert {"first", "folds"} <= set(row["rungs"]) and row["every"] is False
    figure = _figure(Fill.NEXT_OPEN, *AT_CLOSE)
    with pytest.raises(ValueError, match="no verdict before"):
        reproduce.settled(figure.strategy, ())
    with pytest.raises(ValueError, match="no figure on file"):
        reproduce.settled("rsi2_pullback", (reproduce.reproduce(figure, _author()),))
