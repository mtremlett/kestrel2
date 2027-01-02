"""Contract of lab/feasibility.py: the count of passed rules and the percent-a-day number."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from last_year import answered
from test_lab_judge_pot import DAYS, EARLY, EDGE, _books

from desk import day, drills, keeper
from desk.command import CAPITAL
from desk.streak import Streak
from lab import feasibility, judge_final, judge_pot, ladder, ladder_sets
from lab.feasibility import Earned


def test_the_agate_is_judged_in_percent_of_the_capital() -> None:
    passed = ("a", "b", "c")
    assert f"{feasibility.TARGET:.4f}" == "0.0427"  # £100 a day of 234,000
    small = Earned("b", Decimal(600), 30, Decimal(10_000))  # £20 a day: 0.2% of its own
    assert small.per_day == Decimal("0.2")
    alone = feasibility.measure(passed, [small])  # but £20 of the desk's £100 asked
    assert alone.short == ("0.0085% a day, 0.0427% asked",)
    at = Earned("a", CAPITAL * Decimal("0.0005") * 30, 30, CAPITAL)  # 0.05% of CAPITAL
    result = feasibility.measure(passed, [at, small])  # £137 a day of 234,000
    assert (result.passed, f"{result.per_day:.4f}") == (("a", "b", "c"), "0.0585")
    assert result.feasible
    short = feasibility.measure(("a",), [Earned("a", CAPITAL * Decimal("0.0004"), 1, CAPITAL)])
    assert short.short == ("1 rules passed, 3 asked", "0.0400% a day, 0.0427% asked")


def test_three_ladder_passed_rules_give_a_feasibility_number() -> None:
    pays = Earned("a", Decimal(6000), 30, CAPITAL)  # £200 a day, twice the ask
    two = feasibility.measure(("a", "b"), [pays])
    assert (two.passed, two.short) == (("a", "b"), ("2 rules passed, 3 asked",))
    three = feasibility.measure(("a", "b", "c"), [pays])
    assert three.feasible and three.passed == ("a", "b", "c")
    assert f"{three.per_day:.4f}" == "0.0855"  # £200 a day of the desk's 234,000


def test_records_must_match_passed_rules_once_each() -> None:
    with pytest.raises(ValueError, match="not passed: z"):
        feasibility.measure(("a",), [Earned("z", Decimal(1), 1, CAPITAL)])
    with pytest.raises(ValueError, match="two records"):
        feasibility.measure(("a",), [Earned("a", Decimal(1), 1, CAPITAL)] * 2)
    with pytest.raises(ValueError, match="days"):
        Earned("a", Decimal(1), 0, CAPITAL)
    with pytest.raises(ValueError, match="capital"):
        Earned("a", Decimal(1), 1, Decimal(0))


def test_a_sum_exactly_at_the_target_is_never_short_by_a_last_digit() -> None:
    third = Earned("a", Decimal(1000), 30, CAPITAL)  # £33.33... a day, a division that never ends
    passed, under = ("a", "b", "c"), Earned("c", Decimal("999.99"), 30, CAPITAL)
    at = feasibility.measure(passed, [third, replace(third, rule="b"), replace(third, rule="c")])
    assert (at.feasible, f"{at.per_day:.4f}") == (True, "0.0427")  # £100 a day exactly
    penny = feasibility.measure(passed, [third, replace(third, rule="b"), under])
    assert penny.short == ("0.0427% a day, 0.0427% asked",)  # £99.99... a day: a penny short


def test_the_three_are_counted_from_the_new_judges_passed_verdicts_never_the_stopped_old_ladder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """His order of 13 Dec stopped the old ladder, so a pass it wrote is never counted; the new
    judge's verdicts file is read, each strategy once, a paper trial or a refusal never a pass."""
    old = tmp_path / ladder.FOLDER
    old.mkdir()
    stem = next(one.plan.stem for one in ladder_sets.SETS.values() if one.plan)
    stopped = {"cell": ["stopped_rule", "VUKE"], "answer": "PASS", "every": True, "unrun": {}}
    (old / f"{stem}.jsonl").write_text(json.dumps(stopped) + chr(10), encoding="utf-8")
    (old / f"{stem}.reviewed").write_text("stopped_rule #1" + chr(10), encoding="utf-8")
    verdicts = tmp_path / "judge" / "verdicts.jsonl"
    verdicts.parent.mkdir()
    said_rows = [
        ("trend", "passed"),
        ("dip", "paper trial"),
        ("carry", "refused"),
        ("swing", "passed"),
        ("trend", "passed"),
    ]
    verdicts.write_text(
        "".join(
            json.dumps({"strategy": s, "verdict": v, "judged": "2026-12-19"}) + chr(10)
            for s, v in said_rows
        ),
        encoding="utf-8",
    )
    for name in ("trend", "swing", "carry"):
        answered(tmp_path, name)
    verdicts.with_suffix(".reviewed").write_text("trend #6300" + chr(10), encoding="utf-8")
    assert feasibility.main({"KESTREL2_DATA": str(tmp_path)}, []) == 0
    said = capsys.readouterr().out.splitlines()
    assert said[0] == (
        "new ladder: trend, swing passed, 1 of 3 asked (reviewed: trend; owed: swing),"
        " pounds a day not measured"
    )
    assert not any("stopped_rule" in line for line in said), said


def counted(data: Path, capsys: pytest.CaptureFixture[str], *judged: tuple[str, str]) -> str:
    """The count's line after these strategies' verdicts are saved, oldest first, the last year of
    each passed."""
    for one in dict(judged):
        answered(data, one)
    path = data / judge_final.VERDICTS
    path.parent.mkdir(exist_ok=True)
    rows = (json.dumps({"strategy": name, "verdict": said}) + chr(10) for name, said in judged)
    path.write_text("".join(rows), encoding="utf-8")
    assert feasibility.main({"KESTREL2_DATA": str(data)}, []) == 0
    return capsys.readouterr().out


def test_the_count_of_ladder_passed_rules_is_read_from_a_judged_sets_results(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    none = "new ladder: none passed, 0 of 3 asked (reviewed: none; owed: none)"
    assert feasibility.main({"KESTREL2_DATA": str(tmp_path)}, []) == 0  # nothing saved yet
    assert capsys.readouterr().out.startswith(none)
    assert feasibility.main({"KESTREL2_DATA": str(tmp_path)}, ["EPON"]) == 2
    assert "EPON" in capsys.readouterr().err
    assert counted(tmp_path, capsys, ("a", "passed"), ("a", "refused")).startswith(none)


def test_a_passed_rule_counts_toward_the_three_only_once_its_blind_review_is_recorded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    review = (tmp_path / judge_final.VERDICTS).with_suffix(".reviewed")
    review.parent.mkdir()
    review.write_text("a #4550\n\nc #4551\n", encoding="utf-8-sig")
    said = counted(tmp_path, capsys, ("a", "passed"), ("b", "passed"))
    assert "a, b passed, 1 of 3 asked (reviewed: a; owed: b)" in said
    review.write_text("a\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no review id"):
        feasibility.main({"KESTREL2_DATA": str(tmp_path)}, [])


def test_the_three_are_counted_over_every_set_each_rule_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    judged = (("a", "passed"), ("b", "passed"), ("a", "passed"))
    assert "a, b passed" in counted(tmp_path, capsys, *judged)


def test_the_judges_final_answer_is_written_once_and_counted_by_the_a_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """G2: `judge_final.record` is the one writer the A-GATE's count reads; a re-run of the same
    answer on the same rungs adds no line, a changed answer does, and the newest one counts."""
    at = datetime(2026, 12, 20, 18, 0)
    ok, no = judge_final.Said(True), judge_final.Said(False, 2.5, 3.16)
    passed = judge_final.Final(judge_final.Verdict.PASSED, (), 1.5)
    trial = judge_final.Final(judge_final.Verdict.PAPER_TRIAL, ("luck",), 1.5)
    assert judge_final.record(tmp_path, "trend", passed, {"luck": ok, "walk": ok}, at, "abc")
    assert not judge_final.record(tmp_path, "trend", passed, {"walk": ok, "luck": ok}, at)
    assert judge_final.record(tmp_path, "dip", trial, {"luck": no, "walk": ok}, at)
    path = tmp_path / judge_final.VERDICTS
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert rows[0] == {
        "strategy": "trend",
        "verdict": "passed",
        "rungs": {"luck": "pass", "walk": "pass"},
        "luck": [None, None],
        "judged": "2026-12-20T18:00:00",
        "size": 1.5,
        "code_sha": "abc",
    }
    assert [(row["strategy"], row["verdict"]) for row in rows[1:]] == [("dip", "paper trial")]
    assert "none passed" in counted_as_written(tmp_path, capsys)  #: its last year is not seen
    answered(tmp_path, "trend")
    assert "trend passed, 0 of 3 asked" in counted_as_written(tmp_path, capsys)
    assert judge_final.record(tmp_path, "trend", trial, {"luck": no, "walk": ok}, at)
    assert "none passed" in counted_as_written(tmp_path, capsys)


def counted_as_written(data: Path, capsys: pytest.CaptureFixture[str]) -> str:
    """The count's line read from what the writer wrote."""
    assert feasibility.main({"KESTREL2_DATA": str(data)}, []) == 0
    return capsys.readouterr().out


TODAY = date(2026, 12, 29)
UNJUDGED = feasibility.Criterion("whole-pot judgement", False, "no list is frozen")
DRILLED = dict.fromkeys(("go flat", "restart", "lost broker link", "restore a backup"), TODAY)


def test_the_a_gate_is_told_as_criteria_met_of_six_and_first_light_meets_only_its_own() -> None:
    """The A-GATE's six criteria (G2): each measured one is met by its own record and by no other,
    and one whose record was not read never is."""
    none = feasibility.gate(Streak(3, date(2026, 12, 23)), {}, 15, TODAY, UNJUDGED)
    lit = feasibility.gate(Streak(10, None), {}, 15, TODAY, UNJUDGED)
    sixty = feasibility.gate(Streak(10, None, 60, 60, True), {}, 15, TODAY, UNJUDGED)
    drilled = feasibility.gate(Streak(3, None), DRILLED, 15, TODAY, UNJUDGED)
    assert (none.met, lit.met, sixty.met, drilled.met) == (0, 1, 2, 1)
    assert [c.met for c in sixty.criteria] == [True, True, False, False, False, False]
    assert [c.met for c in drilled.criteria] == [False, False, False, False, True, False]
    assert all(c.why for c in none.criteria)
    assert "signature" in none.criteria[-1].name
    assert none.says().startswith("A-GATE: 0 of 6")
    assert sixty.says().startswith("A-GATE: 2 of 6")
    missed = feasibility.gate(Streak(0, TODAY, 3, 2), {}, 15, TODAY, UNJUDGED).criteria[0]
    assert missed.met, "ten in a row once reached stays reached: the sessions after it are the next"


@pytest.mark.parametrize("name", sorted(DRILLED))
def test_one_drill_older_than_thirty_days_leaves_the_drills_unmet(name: str) -> None:
    """Drills count only inside the last 30 days, and each of the four must be there."""
    edge = DRILLED | {name: TODAY - timedelta(days=30)}
    stale = DRILLED | {name: TODAY - timedelta(days=31)}
    absent = {k: v for k, v in DRILLED.items() if k != name}
    assert feasibility.gate(Streak(0, None), edge, 15, TODAY, UNJUDGED).met == 1
    for kept in (stale, absent):
        told = feasibility.gate(Streak(0, None), kept, 15, TODAY, UNJUDGED).criteria[4]
        assert not told.met and name in told.why


def test_too_few_rehearsed_faults_leave_the_drills_unmet() -> None:
    """GROUNDHOG catches at least 15 of December's 18 faults."""
    told = feasibility.gate(Streak(0, None), DRILLED, 14, TODAY, UNJUDGED).criteria[4]
    assert not told.met and "14" in told.why


def test_the_gate_reads_the_latest_day_each_drill_was_kept(tmp_path: Path) -> None:
    """The record only grows, so the latest line of a drill is its day; no record is no drill."""
    assert feasibility.gate_now(tmp_path, TODAY).met == 0
    kept = tmp_path / "desk" / drills.DRILLS_KEPT
    kept.parent.mkdir()
    lines = [f"2026-10-01,{name}" for name in DRILLED] + [f"2026-12-29,{n}" for n in DRILLED]
    kept.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert "all drills fresh" in feasibility.gate_now(tmp_path, TODAY).criteria[4].why
    kept.write_text("yesterday,restart\n", encoding="utf-8")
    with pytest.raises(ValueError, match="drills_kept"):
        feasibility.gate_now(tmp_path, TODAY)


def test_the_gate_reads_the_days_from_the_desks_own_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The day records stand in the data folder's `desk`: read from the data folder itself there
    are none, and FIRST-LIGHT read 0 for ever."""
    asked: list[Path] = []

    def none_kept(root: Path) -> list[day.Record]:
        asked.append(root)
        return []

    monkeypatch.setattr(day, "records", none_kept)
    feasibility.gate_now(tmp_path, TODAY)
    assert asked == [tmp_path / "desk"]


def test_criterion_three_reads_the_frozen_lists_kept_verdict(tmp_path: Path) -> None:
    """RB-1175: the list frozen from the command line, judged once, and its verdict read."""
    home, env = tmp_path / "data", {"KESTREL2_DATA": str(tmp_path / "data")}
    names = [f"book-{n}" for n in range(6)]
    market = np.random.default_rng(3).normal(0.0002, 0.01, DAYS).tolist()
    books = {n: b.returns.tolist() for n, b in zip(names, _books(EDGE, 1.0, 9), strict=True)}
    said = {
        "insample": EARLY,
        "market": market,
        "books": books,
        "times_true_costs": 2,
        "cash": [0.0] * DAYS,
    }
    file = tmp_path / "handed.json"
    file.write_text(json.dumps(said), encoding="utf-8")
    assert judge_pot.command(["freeze", *names], {}) == 2, "no data home to keep the list in"
    assert judge_pot.command(["freeze", *names], env) == 0
    assert judge_pot.command(["freeze", *names, "late"], env) == 2
    today = datetime.now(UTC).date()
    assert "no verdict" in feasibility.gate_now(home, today).criteria[2].why
    assert judge_pot.command([str(file)], env) == 0
    assert feasibility.gate_now(home, today).criteria[2].met


def test_criterion_four_refuses_a_range_written_after_the_sessions_began(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Met on sixty sessions inside a range written before them, their fills' cost within."""
    first, today = date(2027, 1, 4), date(2027, 6, 1)
    order = f"{first:%Y%m%d}-one-VUAG,VUAG,{int(CAPITAL / 100)},100,{first}"
    ledger = tmp_path / "desk" / "ledger.csv"
    ledger.parent.mkdir()
    ledger.write_text(f"execution_id,order_id,symbol,quantity,price,day\n1,{order}\n", "utf-8")

    def kept(count: int, end: str = "100.6") -> None:
        """The records, and the list's line closing at 100 before the sixty and at `end` in them."""
        rows = [
            SimpleNamespace(day=first + timedelta(n), counts=True, profit=0, mismatches=())
            for n in range(count)
        ]
        monkeypatch.setattr(day, "records", lambda _root: rows)
        bars = [
            SimpleNamespace(day=on, close=Decimal(100 if on < begun else end))
            for on in (first + timedelta(n) for n in range(70))
        ]
        monkeypatch.setattr(
            keeper, "saved", lambda _h, _b, lines: (dict.fromkeys(lines, bars), frozenset())
        )

    def cost(data: Path, verdict: str) -> None:
        path = data / feasibility.POT_COST
        path.parent.mkdir(parents=True, exist_ok=True)
        kept = {"verdict": verdict, "through": str(first + timedelta(69))}
        path.write_text(json.dumps(kept), encoding="utf-8")

    def short(data: Path, why: str) -> bool:
        told = feasibility.gate_now(data, today).criteria[3]
        return not told.met and why in told.why.partition("; wanting ")[2]

    low, high, begun = Decimal(0), Decimal("0.6"), first + timedelta(10)
    judge_pot.freeze(tmp_path, ["one"], first)
    kept(11)
    with pytest.raises(ValueError, match="session"):
        feasibility.write_range(tmp_path, low, high, begun)
    kept(10)
    assert short(tmp_path, "a written range")
    with pytest.raises(ValueError, match="low"):
        feasibility.write_range(tmp_path, high, low, first)
    feasibility.write_range(tmp_path, low, high, begun - timedelta(1))
    with pytest.raises(ValueError, match="already"):
        feasibility.write_range(tmp_path, low, Decimal(9), begun - timedelta(1))
    kept(70)
    assert short(tmp_path, "a measured cost"), "no cost verdict is kept"
    cost(tmp_path, "over")
    assert short(tmp_path, "a measured cost")
    cost(tmp_path, "within")
    assert feasibility.gate_now(tmp_path, today).criteria[3].met, "0.6 is the range's own end"
    kept(69)
    assert short(tmp_path, "the sixty sessions")
    for wrong in ("101.2", "99.4"):
        kept(70, wrong)
        assert short(tmp_path, "a gain inside the range")
    late = tmp_path / "late"
    judge_pot.freeze(late, ["one"], first)
    cost(late, "within")
    kept(10)
    feasibility.write_range(late, low, high, begun)
    kept(70)
    assert short(late, "a range written before"), "written on the first session's own day"
