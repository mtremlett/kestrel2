"""Contract of lab/feasibility.py: the count of passed rules and the percent-a-day number."""

import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from desk.command import CAPITAL
from lab import feasibility, ladder, ladder_sets, verdict
from lab.feasibility import Earned


def row(rule: str, line: str = "VUKE", passed: bool = True) -> dict[str, object]:
    return {
        "cell": [rule, line],
        "answer": "PASS" if passed else "FAIL",
        "every": passed,
        "unrun": {},
    }


def test_the_agate_is_judged_in_percent_of_the_capital() -> None:
    rows = [row("a"), row("a", "SPY"), row("b"), row("c"), row("d", passed=False)]
    assert f"{feasibility.TARGET:.4f}" == "0.0427"  # £100 a day of 234,000
    small = Earned("b", Decimal(600), 30, Decimal(10_000))  # £20 a day: 0.2% of its own
    assert small.per_day == Decimal("0.2")
    alone = feasibility.measure(rows, [small])  # but £20 of the desk's £100 asked
    assert alone.short == ("0.0085% a day, 0.0427% asked",)
    at = Earned("a", CAPITAL * Decimal("0.0005") * 30, 30, CAPITAL)  # 0.05% of CAPITAL
    result = feasibility.measure(rows, [at, small])  # £137 a day of 234,000
    assert (result.passed, f"{result.per_day:.4f}") == (("a", "b", "c"), "0.0585")
    assert result.feasible
    short = feasibility.measure([row("a")], [Earned("a", CAPITAL * Decimal("0.0004"), 1, CAPITAL)])
    assert short.short == ("1 rules passed, 3 asked", "0.0400% a day, 0.0427% asked")


def test_three_ladder_passed_rules_give_a_feasibility_number() -> None:
    rows = [row("a"), row("a", "SPY"), row("b"), row("c", passed=False)]
    pays = Earned("a", Decimal(6000), 30, CAPITAL)  # £200 a day, twice the ask
    two = feasibility.measure(rows, [pays])  # a rule passed on two lines counts once
    assert (two.passed, two.short) == (("a", "b"), ("2 rules passed, 3 asked",))
    three = feasibility.measure([*rows, row("c")], [pays])
    assert three.feasible and three.passed == ("a", "b", "c")
    assert f"{three.per_day:.4f}" == "0.0855"  # £200 a day of the desk's 234,000


def test_a_rule_with_a_rung_unrun_is_not_passed() -> None:
    open_rung = row("a") | {"unrun": {"regimes": "no weather"}}
    assert feasibility.passed_rules([open_rung]) == ()


def test_records_must_match_passed_rules_once_each() -> None:
    with pytest.raises(ValueError, match="not passed: z"):
        feasibility.measure([row("a")], [Earned("z", Decimal(1), 1, CAPITAL)])
    with pytest.raises(ValueError, match="two records"):
        feasibility.measure([row("a")], [Earned("a", Decimal(1), 1, CAPITAL)] * 2)
    with pytest.raises(ValueError, match="days"):
        Earned("a", Decimal(1), 0, CAPITAL)
    with pytest.raises(ValueError, match="capital"):
        Earned("a", Decimal(1), 1, Decimal(0))


def test_a_sum_exactly_at_the_target_is_never_short_by_a_last_digit() -> None:
    third = Earned("a", Decimal(1000), 30, CAPITAL)  # £33.33... a day, a division that never ends
    rows, under = [row("a"), row("b"), row("c")], Earned("c", Decimal("999.99"), 30, CAPITAL)
    at = feasibility.measure(rows, [third, replace(third, rule="b"), replace(third, rule="c")])
    assert (at.feasible, f"{at.per_day:.4f}") == (True, "0.0427")  # £100 a day exactly
    penny = feasibility.measure(rows, [third, replace(third, rule="b"), under])
    assert penny.short == ("0.0427% a day, 0.0427% asked",)  # £99.99... a day: a penny short


def test_the_count_of_ladder_passed_rules_is_read_from_a_judged_sets_results(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [row("a"), row("a", "SPY"), row("b"), row("c") | {"unrun": {"regimes": "no weather"}}]
    env = {"KESTREL2_DATA": str(tmp_path)}
    missing = tmp_path / ladder.FOLDER / "set9.jsonl"
    assert feasibility.main(env, ["set9"]) == 1 and str(missing) in capsys.readouterr().err
    missing.parent.mkdir()
    missing.write_text("".join(json.dumps(one) + "\n" for one in rows), encoding="utf-8")
    assert feasibility.main(env, ["set9"]) == 0
    head = "set9: a, b passed, "
    said = "0 of 3 asked (reviewed: none; owed: a, b), pounds a day not measured\n"
    assert capsys.readouterr().out == head + said


def test_a_passed_rule_counts_toward_the_three_only_once_its_blind_review_is_recorded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    results = tmp_path / ladder.FOLDER / "set9.jsonl"
    results.parent.mkdir()
    results.write_text("".join(json.dumps(row(one)) + "\n" for one in "ab"), encoding="utf-8")
    review = results.with_suffix(".reviewed")
    review.write_text("a #4550\n\nc #4551\n", encoding="utf-8-sig")
    assert feasibility.main({"KESTREL2_DATA": str(tmp_path)}, ["set9"]) == 0
    said = "set9: a, b passed, 1 of 3 asked (reviewed: a; owed: b), pounds a day not measured"
    assert capsys.readouterr().out == said + "\n"
    review.write_text("a\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no review id"):
        feasibility.main({"KESTREL2_DATA": str(tmp_path)}, ["set9"])


def test_the_agate_reads_a_sets_pooled_rows_from_their_own_file_and_never_opens_its_table(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    results = tmp_path / ladder.FOLDER / "set9.jsonl"
    results.parent.mkdir()
    results.write_text(json.dumps({"cell": ["a", "VUKE"]}) + chr(10), encoding="utf-8")
    sets = results.parent / "sets"

    def publish(lines_pooled: bool) -> None:
        unrun = {"folds": verdict.POOLED} if lines_pooled else {}
        cells = [
            {"cell": ["a", "VUKE", "L"], "trials": 1, "unrun": unrun},
            row("a", "BASKET") | {"cell": ["a", "BASKET", "L"], "trials": 1},
            row("b", "BASKET", passed=False) | {"cell": ["b", "BASKET", "L"], "trials": 1},
        ]
        verdict.write_table(sets, "set9", "q", cells, ["a", "b"], 1, (1, 2))

    def count() -> str:
        assert feasibility.main({"KESTREL2_DATA": str(tmp_path)}, ["set9"]) == 0
        return capsys.readouterr().out

    publish(True)
    sets.joinpath("set9.json").write_text(
        "{not opened", encoding="utf-8"
    )  # a table it may not read
    assert count().startswith("set9: a passed, 0 of 3 asked")
    publish(False)  # lines judged whole: a basket is no answer
    sets.joinpath("set9.json").write_text("{not opened", encoding="utf-8")
    assert count().startswith("set9: none passed")
    sets.joinpath("set9.pooled.json").unlink()  # no pooled file gives none
    assert count().startswith("set9: none passed")


def test_the_three_are_counted_over_every_set_each_rule_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    stems = [one.plan.stem for one in ladder_sets.SETS.values() if one.plan][:4]
    folder = tmp_path / ladder.FOLDER
    folder.mkdir()
    for stem, rules in zip(stems, ("a", "ab", "c"), strict=False):  # a passed twice; the 4th unrun
        (folder / f"{stem}.jsonl").write_text(
            "".join(json.dumps(row(one)) + chr(10) for one in rules), encoding="utf-8"
        )
    (folder / f"{stems[0]}.reviewed").write_text("a #1" + chr(10), encoding="utf-8")
    first = ladder_sets.SETS["first"].plan
    assert first is not None and first.stem != str(first.tag)  # its table is named by its tag
    with (folder / f"{first.stem}.jsonl").open("a", encoding="utf-8") as out:
        out.write(json.dumps({"cell": ["p", "V"]}) + chr(10))
    (folder / "sets").mkdir()
    pooled = [{"cell": ["p", "V"], "unrun": {"folds": verdict.POOLED}}, row("p", "BASKET")]
    (folder / "sets" / f"{first.tag}.pooled.json").write_text(json.dumps(pooled), encoding="utf-8")
    assert feasibility.main({"KESTREL2_DATA": str(tmp_path)}, []) == 0
    said = capsys.readouterr().out.splitlines()
    named = f"a ({stems[0]}, {stems[1]}), b ({stems[1]}), p ({stems[1]}), c ({stems[2]})"
    assert said[0] == (
        f"all sets: {named} passed, 1 of 3 asked (reviewed: a; owed: b, p, c),"
        " pounds a day not measured"
    )
    assert stems[3] in said[1] and stems[0] not in said[1]
