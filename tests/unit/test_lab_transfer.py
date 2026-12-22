"""The transfer study: settings fitted on one line at a plateau's centre, scored on the others."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import product
from pathlib import Path

import pytest
from test_lab_plateau import FAIL, FIVE, PASS, PEAK, _a_rule_at_every_setting, _verdict
from test_lab_sweep import BAE, _keep

from desk import bars, strategy
from desk.lines import STAMP_DUTY, Line
from lab import (
    batch,
    cell,
    history_bars,
    ladder_parts,
    published,
    rulebook,
    rung,
    sweep,
    transfer,
    universe,
)
from lab.rung import Answer, Verdict
from lab.spec import Reads

pytestmark = pytest.mark.usefixtures(_a_rule_at_every_setting.__name__)
A, B, C = "VUSA", "ISF", "SPY"
FIVE_SETTINGS = [(v,) for v in FIVE]
#: A shows a plateau at 30 to 50, with a peak alone at 10; B only a lone peak at 30.
NOON = datetime(2026, 12, 7, 12, tzinfo=UTC)
EDGE = {(A, 10): PEAK, (A, 30): PASS, (A, 40): PASS, (A, 50): PASS, (B, 30): PEAK}


def _score(name: str, line: Line) -> Verdict:
    return _verdict(
        EDGE.get((line.symbol, int(name) if name.isdigit() else 0), FAIL), name, line.symbol
    )


def _asked(one: Callable[[str, Line], Verdict | str]) -> transfer.Score:
    """A per-name score as the study asks: one line, every name at once."""
    return lambda names, line: {name: one(name, line) for name in names}


def test_a_setting_is_fitted_at_a_plateaus_centre_and_scored_on_the_others_never_a_lone_peak() -> (
    None
):
    lines = [Line(s, "LSE", "GBP", 1) for s in (A, B, C)]
    family = transfer.Family("r", (FIVE,), lambda s: str(s[0]))
    done = transfer.study([family], lines, _asked(_score))
    assert (done.fits, done.bare) == (
        1,
        2,
    ), "only A shows a plateau; B's peak and C's nothing fit none"
    assert {(r.fitted, r.setting, r.line) for r in done.rows} == {
        (f"{A} on LSE", (40,), f"{B} on LSE"),
        (f"{A} on LSE", (40,), f"{C} on LSE"),
    }, "A's centre went to the others, not its peak (10) and not to A itself"
    assert all(r.t == _verdict(FAIL).t for r in done.rows) and {r.answer for r in done.rows} == {
        "FAIL"
    }
    peak = _score("30", lines[1])
    assert (
        peak and peak.passed and (30,) not in {r.setting for r in done.rows}
    ), "B's peak passes alone"


def test_each_line_where_a_rule_fitted_nothing_is_named_with_why() -> None:
    lines = [Line(s, "LSE", "GBP", 1) for s in (A, B, C)]
    family = transfer.Family("r", (FIVE,), lambda s: str(s[0]))

    def asked(one: Callable[[str, Line], Verdict | str]) -> transfer.Score:
        return lambda names, line: {
            n: ("the cell failed: no bars" if line.symbol == C else one(n, line)) for n in names
        }

    done = transfer.study([family], lines, asked(_score))
    assert done.bare == len(done.unfitted) == 2
    assert f"r on {B} on LSE: no plateau, 1 deep" in done.unfitted
    assert f"r on {C} on LSE: the cell failed: no bars" in done.unfitted
    page, data = transfer.report(done, 3)
    assert all(f"- {u}" in page for u in done.unfitted) and data["unfitted"] == [*done.unfitted]


def test_a_fitted_row_names_how_many_settings_it_was_picked_from() -> None:
    lines = [Line(s, "LSE", "GBP", 1) for s in (A, B)]
    fitted = transfer.Family("r", (FIVE[2:],), lambda s: str(s[0]))
    published = transfer.Family("p", (), lambda _s: "pub")
    done = transfer.study([fitted, published], lines, _asked(_score))
    assert {(r.rule, r.tried) for r in done.rows} == {("r", 3), ("p", 1)}
    page, data = transfer.report(done, 2)
    assert "| tried |" in page and {(r["rule"], r["tried"]) for r in data["rows"]} == {
        ("r", 3),
        ("p", 1),
    }


def test_the_study_asks_each_line_once_for_all_its_settings() -> None:
    lines = [Line(s, "LSE", "GBP", 1) for s in (A, B, C)]
    family = transfer.Family("r", (FIVE[:3],), lambda s: str(s[0]))
    published = transfer.Family("p", (), lambda _s: "pub")
    asked: list[tuple[tuple[str, ...], str]] = []

    def counting(names: Sequence[str], line: Line) -> dict[str, Verdict | str]:
        asked.append((tuple(names), line.symbol))
        return {name: _score(name, line) for name in names}

    done = transfer.study([family, published], lines, counting)
    assert [line for _, line in asked] == [A, B, C]
    assert all(set(names) == {*map(str, FIVE[:3]), "pub"} for names, _ in asked)
    assert done.rows == transfer.study([family, published], lines, _asked(_score)).rows


def test_the_study_asks_each_setting_on_each_line_once() -> None:
    lines = [Line(s, "LSE", "GBP", 1) for s in (A, B, C)]
    family = transfer.Family("r", (FIVE,), lambda s: str(s[0]))
    asked: list[tuple[str, str]] = []

    def counting(names: Sequence[str], ln: Line) -> dict[str, Verdict | str]:
        asked.extend((n, ln.symbol) for n in names)
        return {n: _score(n, ln) for n in names}

    transfer.study([family], lines, counting)
    assert len(asked) == len(set(asked)) == len(FIVE) * len(lines)


def test_a_rule_with_only_its_published_setting_is_scored_as_published_on_every_line() -> None:
    lines = [Line(s, "LSE", "GBP", 1) for s in (A, B)]
    done = transfer.study(transfer.families(), lines, _asked(_score))
    assert len(done.rows) == len(strategy.STRATEGIES) * 2 and {r.fitted for r in done.rows} == {
        None
    }
    assert transfer.counts(done, 2).startswith("grid transfer study PRE-REVIEW: 2 lines, 10 scores")


def test_the_study_names_its_day_code_and_run_so_a_stale_one_is_seen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    homes: list[Path] = []

    def pounds(home: Path) -> dict[date, Decimal]:
        homes.append(home)
        return {}

    monkeypatch.setattr(history_bars, "pounds", pounds)
    monkeypatch.setattr(rulebook, "daily", lambda *_: {})  # the five alone: grids are run elsewhere
    other = Line("VOD", "LSE", "GBP", 1, STAMP_DUTY)
    for line, lift in ((BAE, 0), (other, 5)):
        _keep(tmp_path / "store", line, lift)
    argv = [str(tmp_path / "store"), str(tmp_path / "kept"), str(tmp_path)]
    noon = NOON
    transfer.main(argv, lambda: noon)
    assert homes == [tmp_path.resolve()]  # the pound from the one door, the data folder
    first = (tmp_path / transfer.FOLDER / "grid-transfer.json").read_text(encoding="utf-8")
    held = len(bars.daily(tmp_path / bars.LIVE, BAE))  # the CSV holds one bar more, never read
    assert {row["bars"] for row in batch.rows(sweep.journal(tmp_path / "kept", BAE))} == {held}
    transfer.main(argv, lambda: noon)
    sets = tmp_path / transfer.FOLDER
    assert (sets / "grid-transfer.json").read_text(encoding="utf-8") == first
    stamp = json.loads(first)
    code = cell.code_version(module="lab.transfer")
    assert (stamp["made"], stamp["code"]) == (noon.isoformat(), code) and len(stamp["run"]) == 64
    page = (sets / "grid-transfer.md").read_text(encoding="utf-8")
    assert transfer.LABEL in page and all(f in page for f in (noon.isoformat(), code, stamp["run"]))
    transfer.main(argv, lambda: datetime(2026, 12, 8, tzinfo=UTC))  #: a day on: a new day and run
    later = json.loads((sets / "grid-transfer.json").read_text(encoding="utf-8"))
    assert later["made"].startswith("2026-12-08") and later["run"] != stamp["run"]
    assert len(json.loads(first)["rows"]) == len(strategy.STRATEGIES) * 2
    assert (
        capsys.readouterr()
        .out.splitlines()[-1]
        .startswith("grid transfer study PRE-REVIEW: 2 lines")
    )


def test_the_study_takes_his_held_lines_from_the_history_database_never_the_csv_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(history_bars, "pounds", lambda _home: {})
    monkeypatch.setattr(rulebook, "daily", lambda *_: {})
    london = next(ln for ln in universe.WATCHLIST if ln.venue == "LSE")
    research = next(ln for ln in universe.UNIVERSE if ln not in universe.WATCHLIST)
    for line in (london, research):  #: the database holds both, the CSV folder (store) none
        _keep(tmp_path / "elsewhere", line, path=tmp_path / bars.LIVE)
    assert set(transfer.lines(tmp_path)) == {london, research}
    (tmp_path / "store").mkdir()
    transfer.main([str(tmp_path / "store"), str(tmp_path / "kept"), str(tmp_path)], lambda: NOON)
    assert batch.rows(sweep.journal(tmp_path / "kept", london))  # settings tried on the London line


def test_a_line_the_sizing_refuses_is_a_row_answered_refused_naming_why() -> None:
    why = "one share of AZO costs 2900 pounds, more than the room of 2000"
    lines = [Line(s, "LSE", "GBP", 1) for s in (A, B)]

    def score(name: str, line: Line) -> Verdict:
        found = _score(name, line)
        return (
            found and replace(found, answer=Answer.FAULT, refusal=why)
            if line.symbol == B
            else found
        )

    done = transfer.study(transfer.families(), lines, _asked(score))
    refused = [r for r in done.rows if r.answer == "REFUSED"]
    assert {r.line for r in refused} == {f"{B} on LSE"} and all(r.refusal == why for r in refused)
    assert {r.answer for r in done.rows if r.line == f"{A} on LSE"} == {"FAIL"}
    page, data = transfer.report(done, 2)
    assert f"REFUSED: {why}" in page and "REFUSED 5" in transfer.counts(done, 2)
    assert {r["refusal"] for r in data["rows"]} == {None, why}


def test_a_reproduced_rule_is_judged_behind_its_reproductions_on_transfer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sentinel = (object(),)
    made: list[str] = []
    seen: list[object] = []

    def figures(
        rule: str, behind: dict[str, tuple[object, ...]], _door: object
    ) -> tuple[object, ...]:
        if rule not in behind:
            made.append(rule)
            behind[rule] = sentinel
        return behind[rule]

    def judge(*args: object) -> Verdict:
        seen.append(args[4])
        return _verdict("1")

    monkeypatch.setattr(ladder_parts, "_made", figures)
    monkeypatch.setattr(rung, "judge", judge)
    _keep(tmp_path / "store", BAE)
    score = transfer.scorer(tmp_path / bars.LIVE, tmp_path / "kept", {}, lambda _line: ())
    name = next(iter(strategy.STRATEGIES))
    assert score([name], BAE)[name] and score([name], BAE)[name]
    assert seen == [sentinel, sentinel] and made == [name]


def test_a_score_that_could_not_be_judged_keeps_its_reason_in_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lines = [Line(s, "LSE", "GBP", 1) for s in (A, B)]
    done = transfer.study(
        transfer.families(),
        lines,
        _asked(lambda n, ln: "no bars" if ln.symbol == B else _score(n, ln)),
    )
    unjudged = [r for r in done.rows if r.answer is None]
    assert {r.line for r in unjudged} == {f"{B} on LSE"} and {r.refusal for r in unjudged} == {
        "no bars"
    }
    assert "NONE: no bars" in transfer.report(done, 2)[0] and "NONE 5" in transfer.counts(done, 2)
    _keep(tmp_path / "store", BAE)
    score = transfer.scorer(tmp_path / bars.LIVE, tmp_path / "kept", {}, lambda _line: ())
    name = next(iter(strategy.STRATEGIES))
    failed = batch.Failed(cell.Cell(name, BAE, date(2020, 1, 1), date(2021, 1, 1)), "c", "boom")
    monkeypatch.setattr(batch, "run", lambda *_args: (failed,))
    assert score([name], BAE) == {name: "the cell failed: boom"}
    monkeypatch.setattr(batch, "run", lambda *_args: (_ for _ in ()).throw(OSError("disk gone")))
    assert score([name], BAE) == {name: "OSError: disk gone"}


def test_one_rules_fault_on_a_line_leaves_its_other_rules_scored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _keep(tmp_path / "store", BAE)
    score = transfer.scorer(tmp_path / bars.LIVE, tmp_path / "kept", {}, lambda _line: ())
    bad, good = list(strategy.STRATEGIES)[:2]

    def made(rule: str, _behind: object, _door: object) -> tuple[object, ...]:
        if rule == bad:
            raise OSError("no reproduction")
        return ()

    monkeypatch.setattr(ladder_parts, "_made", made)
    monkeypatch.setattr(rung, "judge", lambda *_args: _verdict("1"))
    said = score([bad, good], BAE)
    assert said[bad] == "OSError: no reproduction" and isinstance(said[good], Verdict)


def test_the_study_holds_no_ratio_or_breadth_row() -> None:
    held = {f.rule for f in transfer.families()}
    assert not {n for n, s in rulebook.specs().items() if s.reads is not Reads.OWN} & held


def test_a_row_the_daily_door_does_not_name_is_no_daily_row() -> None:
    """A five-minute rule reads its own line's prices, so the daily door alone leaves it out."""
    book, rule = rulebook.specs(), "vwap_mean_revert"
    assert book[rule].reads is Reads.OWN and rule not in rulebook.daily()
    daily = transfer.daily_rows(book)
    assert daily and rule not in daily


def test_a_catalogue_row_is_a_family_of_its_chain_settings() -> None:
    made = {f.rule: f for f in transfer.families() if f.rule in rulebook.specs() and f.grid}
    one = made["weekly_reversal_jegadeesh"]
    assert len(list(product(*one.grid))) == 3 ** len(one.grid), "a value and a step either side"
    for family in made.values():  # the grid's two ends and its published setting, each a variant
        settings = list(product(*family.grid))
        for setting in (settings[0], settings[len(settings) // 2], settings[-1]):
            assert rulebook.rule(family.named(setting)), family.named(setting)
    assert all(rulebook.rule(one.named(s)) for s in product(*one.grid))
    assert one.named(next(iter(product(*one.grid)))).startswith("weekly_reversal_jegadeesh[")


def test_a_row_with_no_published_rule_on_file_is_never_fitted_and_is_named_left_out() -> None:
    held = {f.rule for f in transfer.families()}
    left = transfer.left_out()
    assert "keltner_breakout" in left and "donchian_channel_breakout" in held
    assert not set(left) & held and all(n not in published.PUBLISHED for n in left)
    done = transfer.study([], [], _asked(_score))
    page, data = transfer.report(done, 0, left)
    assert all(f"- left out, no published rule on file: {n}" in page for n in left)
    assert data["left_out"] == list(left)


def test_settings_are_tried_on_the_fit_lines_only_and_each_fit_is_scored_on_every_other_line() -> (
    None
):
    d = "VUAG"
    lines = [Line(s, "LSE", "GBP", 1) for s in (A, B, C, d)]
    family = transfer.Family("r", (FIVE,), lambda s: str(s[0]))
    published = transfer.Family("p", (), lambda _s: "pub")
    kinds = [family, published]
    asked: list[tuple[str, str]] = []

    def counting(names: Sequence[str], ln: Line) -> dict[str, Verdict | str]:
        asked.extend((n, ln.symbol) for n in names)
        return {n: _score(n, ln) for n in names}

    done = transfer.study(kinds, lines, counting, lines[:2])
    every = {str(s[0]) for s in FIVE_SETTINGS}
    assert {n for n, ln in asked if ln in (A, B)} == every | {"pub"}, "settings tried on A, B"
    assert {n for n, ln in asked if ln in (C, d)} == {"40", "pub"}, "C, D: the fit and published"
    assert {(r.line, r.setting) for r in done.rows if r.rule == "r"} == {
        (f"{ln} on LSE", (40,)) for ln in (B, C, d)
    }, "A's fit is scored on B, C and D"
    assert done.asked == len(asked) == transfer.planned(kinds, lines, lines[:2]) + 2
    assert f"{done.asked} cells asked" in transfer.counts(done, len(lines))


def test_a_held_line_the_store_lacks_is_named_in_the_study_never_dropped() -> None:
    held = [Line(s, "LSE", "GBP", 1) for s in (A, B, C)]
    family = transfer.Family("r", (FIVE,), lambda s: str(s[0]))
    done = transfer.study([family], held[:2], _asked(_score), held)
    assert done.unheld == (f"{C} on LSE",) and done.fits == 1, "A and B fitted as before"
    page, data = transfer.report(done, 2)
    assert f"1 held lines not in the store: {C} on LSE" in page
    assert data["unheld"] == [f"{C} on LSE"]
