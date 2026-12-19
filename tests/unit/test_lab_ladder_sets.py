"""The ladder's sets trade a line only on the days it was a member of its list."""

from __future__ import annotations

import ast
import importlib
import itertools
import json
import math
import random
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import bars, collector, messenger
from desk.lines import LINES, Line
from desk.store import Bar
from lab import (
    cell,
    folds,
    history_bars,
    intraday,
    ladder,
    ladder_epon,
    ladder_kept,
    ladder_parts,
    ladder_pool,
    ladder_set_epon,
    ladder_set_gap,
    ladder_set_lev,
    ladder_set_var,
    ladder_sets,
    ladder_survivors,
    ladder_table,
    market,
    members,
    reproduce,
    rulebook,
    trials,
    universe,
    variants,
    verdict,
)
from lab.cell import Cell
from lab.ladder import END, START
from lab.members import Change, Record
from lab.rung import Answer

STAYS, LEFT, JOINED = (Line(s, "US", "USD", 1) for s in ("STAY", "LEFT", "NEW"))
RECORD = Record(
    (STAYS, JOINED),
    (Change(date(2018, 3, 1), "NEW", True), Change(date(2015, 6, 1), "LEFT", False)),
)
LONDON = next(line for line in LINES if line.venue == "LSE")


def test_a_line_is_traded_only_while_a_member_and_a_london_line_says_it_is_not_corrected() -> None:
    cells, notes = ladder_survivors.survivors(
        ["breakout_20_10"], [STAYS, LEFT, JOINED, LONDON], {"SP500": RECORD}
    )
    spans = {c.line.symbol: (c.start, c.end) for c in cells}
    assert spans["LEFT"] == (START, date(2015, 5, 31))  #: out on the day it left
    assert spans["NEW"] == (date(2018, 3, 1), END)
    assert spans["STAY"] == (START, END)
    assert spans[LONDON.symbol] == (START, END)
    assert f"NEW (US): {members.bias('SP500', date(2018, 3, 1))}" in notes  #: its list's bias
    assert f"STAY (US): {members.bias('SP500', members.FIRST)}" in notes  #: from the record's start
    assert notes[-1] == f"{LONDON.symbol} (LSE): survivorship: not corrected"


def test_the_real_lists_trade_a_leaver_only_up_to_its_leaving() -> None:
    gone = next(c for c in members.RECORDS["SP500"].changes if not c.joined)
    line = Line(gone.symbol, "US", "USD", 1)
    (cell,), _ = ladder_survivors.survivors(["breakout_20_10"], [line], members.RECORDS)
    assert cell.end < gone.day


def _door(
    home: Path,
    answers: list[str],
    monkeypatch: pytest.MonkeyPatch,
    argv: tuple[str, ...] = (),
    met: bool = True,
) -> int:
    """The command, given argv, after set EPON's cells each hold one folds answer, its known
    answer reproduced (`met`) or missed (`test_lab_reproduce` makes it from planted bars)."""
    rows = [
        {"cell": ["r", f"L{i}"], "rungs": {"folds": [a, "no years"]}} for i, a in enumerate(answers)
    ]
    (home / "ladder").mkdir(parents=True)
    (home / "ladder" / "EPON.jsonl").write_text("".join(json.dumps(r) + chr(10) for r in rows))
    monkeypatch.setattr(ladder_sets, "main", lambda *_: 0)
    monkeypatch.setattr(ladder_table, "known", lambda _: ("NOT PUBLISHED: missed", met))
    return ladder.door({"KESTREL2_DATA": str(home)}, argv)


def test_the_door_says_the_faults_of_every_set_that_keeps_a_results_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The door reads each set's results file by its `plan` in `ladder_sets.SETS`, one home."""
    rows = [{"cell": ["r", f"L{i}"], "rungs": {"folds": ["FAULT", "no years"]}} for i in range(3)]
    (tmp_path / "ladder").mkdir()
    (tmp_path / "ladder" / "TRAWL.jsonl").write_text("".join(json.dumps(r) + chr(10) for r in rows))
    monkeypatch.setattr(ladder_sets, "main", lambda *_: 0)
    assert ladder.door({"KESTREL2_DATA": str(tmp_path)}, ["trawl"]) == 1
    assert "FAULT: 3 of 3 cells at rung folds: no years" in capsys.readouterr().out
    monkeypatch.setattr(ladder_sets, "main", lambda *_: ladder_sets.WAITS)  #: no plan: its own
    assert {ladder.door({"KESTREL2_DATA": str(tmp_path)}, [w]) for w in ("gap", "no")} == {3}


def test_the_door_judges_faults_on_the_sets_planned_cells_never_an_old_kept_cell(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three FAULT rows outside the plan and three FAIL rows inside it end green; one FAULT row
    inside the plan ends red, naming its rung."""

    def kept(answers: list[str]) -> list[dict[str, object]]:
        return [
            {"cell": ["r", f"L{i}"], "rungs": {"folds": [a, "no years"]}}
            for i, a in enumerate(answers)
        ]

    folder = tmp_path / "ladder"
    folder.mkdir()
    monkeypatch.setattr(ladder_sets, "main", lambda *_: 0)
    planned = [["r", f"L{i}"] for i in range(3, 6)]
    (folder / "EPON.planned.json").write_text(json.dumps({"cells": 3, "keys": planned}))
    for answers, code in ((["FAULT"] * 3 + ["FAIL"] * 3, 0), (["FAULT"] * 3 + ["FAULT"] * 3, 1)):
        rows = "".join(json.dumps(r) + chr(10) for r in kept(answers))
        (folder / "EPON.jsonl").write_text(rows)
        monkeypatch.setattr(ladder_table, "known", lambda _: ("", True))
        assert ladder.door({"KESTREL2_DATA": str(tmp_path)}, []) == code
        said = capsys.readouterr().out
        assert ("FAULT: 3 of 3 cells at rung folds" in said) == bool(code)
    assert "6 of 6" not in said


def test_set_lev_holds_inverse_leveraged_lines() -> None:
    def fund(symbol: str, factor: int) -> Line:
        return Line(symbol, "US", "USD", abs(factor), stated=factor, cited=factor, source="page")

    lines = (STAYS, fund("UP3", 3), fund("DN3", -3), fund("DN2", -2), fund("SH1", -1))
    held = ladder_set_lev.leveraged(lines)
    #: long and inverse alike; a plain or a 1x inverse fund is no leveraged line
    assert [(line.symbol, line.inverse) for line in held] == [("UP3", 0), ("DN3", 1), ("DN2", 1)]


def test_a_set_whose_cells_all_fault_ends_red_naming_the_rung_and_real_fails_end_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _door(tmp_path / "a", ["FAULT"] * 3, monkeypatch) == 1
    assert "FAULT: 3 of 3 cells at rung folds: no years" in capsys.readouterr().out
    assert _door(tmp_path / "b", ["FAIL"] * 3, monkeypatch) == 0
    assert "FAULT" not in capsys.readouterr().out
    assert _door(tmp_path / "m", ["FAIL"] * 3, monkeypatch, met=False) == 1  #: known answer missed
    assert "NOT PUBLISHED: missed" in capsys.readouterr().out
    assert _door(tmp_path / "c", ["FAULT"] * 3, monkeypatch, ("intraday",)) == 0  #: own table
    assert "FAULT" not in capsys.readouterr().out


def test_the_ladder_door_has_no_scalping_set_that_never_ran() -> None:
    assert "scalping" not in ladder_sets.SETS
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("lab.scalping")


def test_epon_and_its_table_find_a_market_held_only_among_the_reference_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_lab_ladder import AAPL, EDGE, ISF, VUSA, _door

    from desk import lines
    from lab import basket, weather

    traded = tuple(x for x in LINES if x not in lines.REFERENCE)
    for bound in (lines, ladder_table, ladder_set_epon):  #: SPY moved out of LINES for this box
        monkeypatch.setattr(bound, "LINES", traded, raising=False)  #: the cell's own: its box's
    spy = next(x for x in lines.REFERENCE if x.symbol == "SPY")  #: held only as a reference
    seen, asked = list[basket.Against | None](), list[Line]()
    row, pounds = basket.row, {bar.day: Decimal("0.8") for bar in EDGE}

    def spied(*a: Any) -> Any:
        seen.append(a[5])
        return row(*a)

    def read(one: Line) -> tuple[Bar, ...]:
        asked.append(one)
        return ()

    monkeypatch.setattr(basket, "row", spied)
    for line, beside in ((VUSA, ISF), (AAPL, spy)):  #: each basket beside its venue's market
        todo = [Cell("breakout_20_10", line, START, END)]
        door = _door({line: EDGE, beside: EDGE})
        ladder_table.baskets(door, pounds, todo, ["breakout_20_10"], ladder_set_epon.EPON)
        against = seen.pop()
        assert against is not None
        assert (against.line, against.bars, against.rates) == (beside, EDGE, pounds)
    monkeypatch.setattr(weather, "contest", lambda *_, **__: ())
    ladder_set_epon.weather_line(tmp_path, read, [], {})
    assert asked == [spy]  #: the weather contest's market, SPY as a reference line


def test_a_basket_stands_on_its_one_pooled_stress_never_the_first_short_of_a_pass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_lab_ladder import EDGE, ISF, VUSA, _door

    from lab import basket
    from lab.cell import Cell

    seen: list[Answer] = []
    row, said = basket.row, iter((Answer.FAIL,))

    def spy(*a: Any) -> Any:
        seen.append(a[4])
        return row(*a)

    monkeypatch.setattr(basket, "row", spy)
    behind, made = [], type("Made", (tuple,), {})()  #: the rule's reproductions, one object

    def stress(*a: Any) -> tuple[Answer, str]:
        behind.append(a[3])
        return next(said), "planted"

    monkeypatch.setattr(verdict, "stress_answer", stress)
    monkeypatch.setattr(ladder_table, "_made", lambda *_: made)
    todo = [Cell("breakout_20_10", line, START, END) for line in (VUSA, ISF)]
    ladder_table.baskets(_door({VUSA: EDGE, ISF: EDGE}), {}, todo, [todo[0].strategy], ladder.FIRST)
    assert seen == [Answer.FAIL]  #: the basket stands on its one pooled stress
    assert [one is made for one in behind] == [True]  #: asked once, behind the rule's figures


def test_every_public_function_of_the_ladder_table_has_a_caller_in_the_lab() -> None:
    """A1.3: a public function of the table that no lab/ or desk/ code calls, its own included,
    is dead code (a `def` is never a name read)."""
    own = Path(ladder_table.__file__)
    tree = ast.parse(own.read_text(encoding="utf-8"))
    public = {f.name for f in tree.body if isinstance(f, ast.FunctionDef) and f.name[0] != "_"}
    named: set[str] = set()
    for module in [*own.parent.glob("*.py"), *(own.parent.parent / "desk").glob("*.py")]:
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            named |= {getattr(node, "attr", ""), getattr(node, "id", "")}
            named |= {a.name for a in getattr(node, "names", ()) if isinstance(a, ast.alias)}
    assert sorted(public - named) == []


def test_the_weather_contest_tries_the_vix_layer_the_collector_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REG-07: the VIXCLS the collector knew at the run's start, read before the run, is the
    fourth layer, a trial; with none held, macro says it cannot score, never dropped."""
    series = []
    for n in range(1500):
        wave = 0.1 * math.sin(n / 37) + (0.04 + 0.03 * math.sin(n / 40)) * math.sin(n / 3)
        close = Decimal(str(round(100 * math.exp(0.0004 * n + wave), 4)))
        series.append(Bar(date(2015, 1, 1) + timedelta(days=n), close, close, close, close, 1))
    vix = tuple(
        (b.day, Decimal(str(round(20 + 8 * math.sin(n / 29), 2)))) for n, b in enumerate(series)
    )
    held = [Line("AAA", "US", "USD", 1), Line("BBB", "US", "USD", 1)]
    for given, said_macro in ((vix, "macro joins|macro stays out"), ((), "macro cannot score")):
        said = ladder_set_epon.weather_line(tmp_path, lambda _: series, held, dict(given))
        layers = json.loads((tmp_path / "ladder" / "sets" / "weather.json").read_text())["layers"]
        assert [x["layer"] for x in layers] == ["volatility", "drawdown", "breadth", "macro"]
        scored = layers if given else layers[:3]
        assert all(x["worst_fold"] and x["trend_worst_fold"] and x["trials"] == 4 for x in scored)
        assert said.startswith("weather: volatility ") and said.endswith("; 4 trials")
        assert any(one in said for one in said_macro.split("|"))
    asked: list[Any] = []

    def planted(*a: Any) -> tuple[()]:
        asked.append(a)
        return ()

    monkeypatch.setattr(collector, "macro", planted)
    monkeypatch.setattr(ladder_set_epon, "store", lambda _: pytest.fail("the store before VIX"))
    with pytest.raises(pytest.fail.Exception):
        ladder_set_epon.judge(tmp_path)
    ((home, name, began),) = asked  #: read once, first, at an aware moment
    assert (home, name, began.tzinfo) == (tmp_path, "VIXCLS", UTC)


def test_set_var_enters_no_quarry_rows_variants(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """B6, one family per question: a ranged QUARRY row (`ladder_epon.QUARRY`) is never VAR's."""
    published, old = [s for s in rulebook.specs().values() if s.ranges][:2]
    quarry = replace(old, source=f"{ladder_epon.QUARRY} the old desk's family")
    monkeypatch.setattr(rulebook, "specs", lambda *_: {s.name: s for s in (published, quarry)})
    made = len(variants.variants(published))
    assert ladder_set_var.entered(tmp_path).startswith(f"SET VAR: {made} variants entered, {made}")
    register = tmp_path / "ladder" / "VAR.trials.jsonl"
    assert trials.count(register, ladder_set_var.VAR.question) == made


def test_the_door_takes_intraday_and_variants_and_refuses_an_unknown_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(history_bars, "pounds", lambda _: {})
    monkeypatch.setattr(history_bars, "lines", lambda _: ())
    monkeypatch.setattr(intraday, "judge_set", lambda *_: "SET INTRADAY: stub")
    env, phone, noon = (
        {"KESTREL2_DATA": str(tmp_path)},
        list[str](),
        datetime(2026, 1, 2, 12, tzinfo=UTC),
    )

    def post(text: str) -> int:
        phone.append(text)
        return len(phone)

    def door(_: object) -> messenger.Post:
        return post

    for _ in range(2):  #: a finished set is told his phone once a day, under its tag
        assert ladder_sets.main(env, ["intraday"], door, lambda: noon) == 0
        assert capsys.readouterr().out == "SET INTRADAY: stub\ntelegram: told, message 1\n"
    monkeypatch.setattr(intraday, "judge_set", lambda *_: "SET INTRADAY: judged again")
    assert ladder_sets.main(env, ["intraday"], door, lambda: noon) == 0  #: another answer: told
    assert phone == ["SET INTRADAY: stub", "SET INTRADAY: judged again"]
    assert ladder_sets.main(env, ["intraday"], messenger.telegram) == 1  #: no key: said, red
    assert "judged again\ntelegram: NOT TOLD, no TELEGRAM_BOT_TOKEN" in capsys.readouterr().out
    cut = ladder_sets.told(tmp_path, "3 cells, 1 not judged", noon, lambda: door(0))
    assert cut == "telegram: not told, the set ended with no SET line" and len(phone) == 2
    quarry = ladder_epon.QUARRY  #: the old desk's rows are never VAR's (B6)
    published = {n: s for n, s in rulebook.specs().items() if not s.source.startswith(quarry)}
    made = variants.family(published)  #: every ranged published row's variants, each a trial
    assert len(made) > 12 and len({v.spec.name for v in made}) == len(made)
    for _ in range(2):  #: entered again, counted once
        assert ladder.door(env, ["variants"]) == 0  #: VAR's own results, never EPON's
        said = capsys.readouterr().out
        assert f"SET VAR: {len(made)} variants entered, {len(made)} trials" in said
    register = tmp_path / "ladder" / "VAR.trials.jsonl"
    assert trials.count(register, ladder_set_var.VAR.question) == len(made)
    with pytest.raises(SystemExit, match="intraday"):
        ladder_sets.main(env, ["nonsense"])


def test_a_named_hole_never_refuses_the_set_and_an_unnamed_one_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-RUNNER-575: a line with a hole the greenkeeper named (no source holds it) is left out of
    the set, which judges the rest; any other hole still refuses the set; a malformed file of
    named holes names itself, never passed."""
    from test_lab_ladder import EDGE, ISF, NOISE, VUSA, _door

    ran: list[tuple[Cell, ...]] = []

    def pool(*a: Any, **_: Any) -> str:
        ran.append(a[3])
        return ladder.run(a[0], a[1](), *a[2:])

    monkeypatch.setattr(ladder_pool, "run", pool)
    holed = _door({VUSA: EDGE[:4] + EDGE[5:], ISF: NOISE})  #: VUSA lacks 2010-01-05
    named, rule = tmp_path / market.HOLES_FILE, ["trend_50_200"]

    def judged() -> str:
        go = ladder_set_epon.pooled(lambda: holed)
        return ladder_set_epon.epon(tmp_path, holed, {}, [VUSA, ISF], rules=rule, go=go)

    named.write_text('{"VUSA": ["2010-01-06"]}', "utf-8")  #: another day named: not this one
    with pytest.raises(folds.Gaps, match="first VUSA has no bar on 2010-01-05"):
        judged()
    named.write_text('{"VUSA": ["2010-01-05"]}', "utf-8")
    said = judged()  #: the set runs, VUSA left out (never judged across its hole), ISF judged
    assert [c.line for c in ran[0]] == [ISF] and "; 1 left out, a hole no source holds" in said
    note = "VUSA (LSE): left out, 1 session no source holds (the greenkeeper's), the first 2010"
    assert note in (tmp_path / "ladder" / "sets" / "EPON.md").read_text()
    for bad in ('{"VUSA": "2010-01-05"}', '{"VUSA": ["5 Jan"]}', '{"VUSA": ['):
        named.write_text(bad, "utf-8")
        with pytest.raises(ValueError, match=f"{market.HOLES_FILE}: .*so no hole is named"):
            judged()


def test_the_pooled_set_refuses_input_gaps_and_a_set_over_one_percent_fault_is_withheld(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_lab_ladder import AAPL, EDGE, ISF, NOISE, SPY, VUSA, _door

    from lab.cell import Cell

    ran: list[object] = []
    monkeypatch.setattr(ladder_pool, "run", lambda *a, **_: ran.append(a))  #: the pool never begun
    rule = ["trend_50_200"]
    holed = _door({VUSA: EDGE, ISF: NOISE[:4] + NOISE[5:]})  #: ISF lacks a session (L20)
    with pytest.raises(folds.Gaps, match="refuses to start, first ISF has no bar on 2010-01-05"):
        ladder_set_epon.epon(
            tmp_path, holed, {}, [VUSA], rules=rule, go=ladder_set_epon.pooled(lambda: holed)
        )
    assert not ran and not (tmp_path / "ladder").exists()
    dollar, todo = _door({AAPL: EDGE, SPY: NOISE}), [Cell(rule[0], AAPL, START, END)]
    pounds = {bar.day: Decimal("0.8") for bar in EDGE if bar != EDGE[50]}  #: a pound day missing
    ladder_set_epon.pooled(lambda: dollar)(tmp_path, dollar, pounds, todo)
    assert ran  #: its cell's named gap (`ladder.preflight`), never a refused set
    ran.clear()  #: O95 I2: an unrated pound day never hides the same line's missing session
    both = _door({AAPL: EDGE[:4] + EDGE[5:], SPY: NOISE})
    with pytest.raises(folds.Gaps, match="refuses to start, first AAPL has no bar on 2010-01-05"):
        ladder_set_epon.pooled(lambda: both)(tmp_path, both, pounds, todo)
    assert not ran
    monkeypatch.setattr(ladder_pool, "run", lambda *a, **_: ladder.run(a[0], a[1](), *a[2:]))
    whole = _door({VUSA: EDGE, ISF: NOISE})
    said = ladder_set_epon.epon(
        tmp_path, whole, {}, [VUSA, ISF], rules=rule, go=ladder_set_epon.pooled(lambda: whole)
    )
    assert "NOT PUBLISHED: " in said
    assert "## NOT PUBLISHED" in (tmp_path / "ladder" / "sets" / "EPON.md").read_text()


def test_epon_publishes_with_under_one_percent_faults() -> None:
    """L20: set EPON's table is published while at most 1% of its cells FAULT: the set's own
    door publishes 1 FAULT in 100 cells and withholds 2, naming the rung and its share (a whole
    set with no FAULT, published: the canary below)."""
    sound = {"rungs": {"first": ["PASS", "judged"], "folds": ["PASS", "judged"]}}
    fault = {"rungs": {"first": ["PASS", "judged"], "folds": ["FAULT", "no years"]}}
    one = [fault] + [sound] * 99
    assert ladder_parts.faults(one) == (["FAULT: 1 of 100 cells at rung folds: no years"], True)
    stop, shown = ladder_parts.faults([fault, *one[:-1]])
    assert not shown and stop[-1] == "NOT PUBLISHED: 2 of 100 cells FAULT, 100 judged"


FOLDED = (
    END.year - 1 - folds.YEARS + 1
)  #: the first of the five fold years (END falls before 31 Dec)
EARLIEST = date(FOLDED, 1, 1) - timedelta(378)  #: the least warm-up a rule needs to trade in it


def _waves(seed: int, first: date) -> tuple[Bar, ...]:
    """A line every EPON rule trades in every year to the window's end: a slow wave (a year's
    momentum turns), a fast one (new highs, pullbacks, undercut lows), every 90 days 30 still
    days broken by a 3% jump (Bollinger's squeeze), one heavy day in five (Zanger's volume)."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test walk, not a secret
    out, last, drift, t = [], Decimal(20), 0.0, 0
    for n in range((END - first).days + 1):
        still = n % 90 < 30
        t += not still
        drift += 0.03 * (n % 90 == 30) + (0 if still else rng.gauss(0, 0.01))
        wave = 0.25 * math.sin(2 * math.pi * t / 200) + 0.08 * math.sin(2 * math.pi * t / 40)
        close, wide = (
            Decimal(f"{20 * math.exp(wave + drift):.2f}"),
            Decimal("1.002" if still else "1.01"),
        )
        high, low = max(last, close) * wide, min(last, close) / wide
        heavy = rng.choice((1, 1, 1, 1, 3)) * 1_000_000
        out.append(Bar(first + timedelta(n), (last + close) / 2, high, low, close, heavy))
        last = close
    return tuple(out)


def test_the_canary_judges_no_day_before_its_five_folds_need() -> None:
    """O410: a canary line begins no earlier than its first fold year less the warm-up the rules
    need (the folds rung's own YEARS), and each wave's first day is that one."""
    assert date(END.year, 12, 31) > END
    assert date(2019, 12, 20) == EARLIEST
    assert _waves(9, EARLIEST)[0].day == EARLIEST


def test_a_canary_set_on_its_fixture_faults_under_one_percent_and_publishes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The EPON canary (premortem, 29 Nov: 5.2% of sampled cells FAULT): every EPON rule on a
    London line and its market, ISF, which begins 200 days after it, with Raschke's rule still
    holding at the window's end (marked at its last close, never sold), faults on no cell and
    publishes behind its known answer, a planted figure on a line of its own (SPY's fifteen
    years are no fixture). LAD-09 stands: every rule trades in each of its five folds, or its
    cell FAULTs."""
    from test_lab_ladder import ISF, VUSA, _door
    from test_lab_reproduce import AT_CLOSE, _bars, _figure

    sgln = next(line for line in LINES if line.symbol == "SGLN")
    known = replace(_figure(reproduce.Fill.CLOSE, *AT_CLOSE), line=sgln)
    monkeypatch.setattr(reproduce, "FIGURES", (*reproduce.FIGURES, known))
    monkeypatch.setattr(reproduce, "KNOWN", known.strategy)
    book = {VUSA: _waves(9, EARLIEST), ISF: _waves(10, EARLIEST + timedelta(200))}
    never = cell.run(Cell("raschke_swing", ISF, book[ISF][0].day, END), book[ISF])
    assert never.trades[-1].sold is None
    door = _door(book | {sgln: _bars()})  #: the known answer's line, never a cell of the set
    said = ladder_set_epon.epon(tmp_path, door, {}, [VUSA, ISF], go=ladder.run)
    table = (tmp_path / "ladder" / "sets" / "EPON.md").read_text("utf-8")
    assert "40 cells" in said and "FAULT 0;" in said and "NOT PUBLISHED" not in said + table
    assert "- reproduced: the author's result, a planted author" in table
    assert all(f"| {rule} | " in table for rule in ladder_epon.eponymous())


WHOLE = replace(ladder_set_epon.EPON, pooled=False)  #: these judge every rung of the whole line


def test_a_planted_edge_passes_the_whole_ladder_and_noise_does_not(tmp_path: Path) -> None:
    """O326 ('how will you know the updated rungs logic is good?'): one rule on two lines whose
    walks carry a planted edge (a rise after each breakout), judged by set EPON's own door and
    every rung, goes forward pooled (its basket INCUBATE or PASS); the same walks with the edge
    taken out, the one thing changed, FAIL on every line and pooled."""
    from test_lab_ladder import AAPL, NOISE, SPY, _door
    from test_lab_rung import _walk

    nvda = next(line for line in LINES if line.symbol == "NVDA")
    pounds = {bar.day: Decimal("0.8") for bar in NOISE}

    def answers(push: float, plan: ladder.Plan = WHOLE) -> dict[str, str]:
        book = {
            line: tuple(replace(b, volume=1_000_000) for b in _walk(seed, push, push, days=3100))
            for line, seed in ((AAPL, 11), (nvda, 12))
        }
        home = tmp_path / f"{push}{plan.pooled}"
        rule = ["breakout_20_10"]
        ladder_set_epon.epon(
            home, _door(book | {SPY: NOISE}), pounds, [*book], rules=rule, plan=plan
        )
        (judged,) = json.loads((home / "ladder" / "sets" / "EPON.json").read_text())["rules"]
        return {one["cell"][1]: one.get("answer", "-") for one in judged["cells"]}

    edge = answers(0.012)
    assert edge.keys() == {"AAPL", "NVDA", "BASKET"} and edge["BASKET"] in ("INCUBATE", "PASS")
    assert answers(0) == dict.fromkeys(edge, "FAIL")
    pooled = answers(0.012, ladder_set_epon.EPON)  #: the set as the desk runs it
    assert pooled["BASKET"] in ("INCUBATE", "PASS") and pooled["AAPL"] == pooled["NVDA"] == "-"
    assert answers(0, ladder_set_epon.EPON) == dict.fromkeys(edge, "FAIL")


def test_a_set_whose_inputs_have_gaps_waits_for_the_fill_by_its_own_exit_never_a_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from test_lab_ladder import ISF, NOISE, VUSA, _door

    holed = _door({VUSA: NOISE, ISF: NOISE[:4] + NOISE[5:]})  #: ISF lacks a session (L20)
    monkeypatch.setattr(history_bars, "reader", lambda _: holed)
    monkeypatch.setattr(history_bars, "pounds", lambda _: {})
    monkeypatch.setattr(history_bars, "lines", lambda _: (VUSA,))
    monkeypatch.setattr(collector, "macro", lambda *_: ())  #: the store's other door
    phone: list[object] = []

    def door(keys: object) -> messenger.Post:
        phone.append(keys)  #: opened only to tell his phone
        return len

    env = {"KESTREL2_DATA": str(tmp_path)}
    with pytest.raises(SystemExit) as ended:
        ladder_sets.main(env, [], door)
    assert ended.value.code == ladder_sets.WAITS != 1  #: a wait for the greenkeeper, not a fault
    said = capsys.readouterr()
    assert said.err.startswith("ladder: the set waits for the store's next fill: ")
    assert "refuses to start, first ISF has no bar on 2010-01-05" in said.err
    assert not phone and not said.out and not (tmp_path / "ladder").exists()  #: no register


def test_only_a_gap_refusal_waits_and_no_cell_takes_it_for_its_own_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_lab_ladder import EDGE, ISF, NOISE, VUSA, _door

    def planted(*_: object) -> str:
        raise ValueError("a planted fault")

    monkeypatch.setattr(ladder_sets, "_judged", planted)
    with pytest.raises(ValueError, match="a planted fault"):  #: a fault ends the command as one
        ladder_sets.main({"KESTREL2_DATA": str(tmp_path)}, [], lambda _: len)

    def holed(*_: object) -> dict[str, Any]:
        raise folds.Gaps("a planted gap")

    monkeypatch.setattr(verdict, "judge", holed)  #: a gap met inside a cell's rungs
    todo, whole = [Cell("breakout_20_10", VUSA, START, END)], _door({VUSA: EDGE, ISF: NOISE})
    with pytest.raises(folds.Gaps, match="a planted gap"):  #: the set waits, never judged around it
        ladder.run(tmp_path, whole, {}, todo)


def test_each_finished_set_writes_its_results_file_and_summary(tmp_path: Path) -> None:
    """LAD-09, LAD-03: a finished set leaves its table and its cells file - every rule, every
    rung's verdict with its reason, the trials it was judged against, what goes forward - and
    one summary to his phone, told once for its answer."""
    from test_lab_ladder import EDGE, ISF, NOISE, VUSA, _door

    noon, rule = datetime(2026, 11, 14, 12, tzinfo=UTC), ["breakout_20_10"]
    book = _door({VUSA: EDGE, ISF: NOISE})
    said = ladder_set_epon.epon(tmp_path, book, {}, [VUSA], lambda: noon, rule, ladder.run, WHOLE)
    table = tmp_path / "ladder" / "sets" / "EPON.md"
    assert said.splitlines()[-1].startswith("SET EPON: 1 rules, ")
    assert said.splitlines()[-1].endswith(f" passed, table {table}")
    md = table.read_text("utf-8")
    assert "rungs built: " in md and "goes forward" in md and "| breakout_20_10 | " in md
    data = json.loads(table.with_suffix(".json").read_text("utf-8"))
    (judged,) = [one for one in data["rules"] if one["rule"] == "breakout_20_10"]
    assert [c["cell"][1] for c in judged["cells"]] == ["VUSA", "BASKET"] and "passed" in judged
    for one in judged["cells"]:  #: every rung's verdict with its reason, and its trials
        assert one["answer"] and one["trials"] == data["trials"] >= 1
        assert one["rungs"] and all(len(why) == 2 and why[1] for why in one["rungs"].values())
    phone: list[str] = []

    def post(text: str) -> int:
        phone.append(text)
        return len(phone)

    def door() -> messenger.Post:
        return post

    assert ladder_sets.told(tmp_path, said, noon, door) == "telegram: told, message 1"
    ladder_sets.told(tmp_path, said, noon, door)  #: the same answer the same day: told once
    assert len(phone) == 1 and said.splitlines()[-1] in phone[0]


def test_a_stopped_pass_writes_no_table_and_the_survivorship_line_counts_the_uncorrected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def stopped(*_: object) -> str:
        raise ladder_pool.Stopped("STOP")

    def judged() -> str:
        return ladder_set_epon.epon(
            tmp_path, lambda _line: (), {}, [STAYS], rules=["breakout_20_10"], go=stopped
        )

    with pytest.raises(ladder_pool.Stopped, match="^stopped after a unit: STOP$"):
        judged()
    assert not (tmp_path / "ladder").exists()  #: no register
    monkeypatch.setattr(ladder_kept.Kept, "get", lambda *_: {})  #: every cell kept from before
    with pytest.raises(ladder_pool.Stopped):  #: a pass stopped after an earlier whole one:
        judged()  #: its old rows are not this pass's table
    assert not (tmp_path / "ladder").exists()  #: no register

    def door(_: object) -> messenger.Post:
        raise AssertionError("a stopped pass is never told his phone")

    monkeypatch.setattr(ladder_sets, "_judged", lambda *_: stopped())
    assert ladder_sets.main({"KESTREL2_DATA": str(tmp_path)}, [], door) == 0
    assert capsys.readouterr().out == "stopped after a unit: STOP\n"
    _, notes = ladder_survivors.survivors(["breakout_20_10"], [STAYS, LONDON], {"SP500": RECORD})
    assert ladder_survivors.survivorship_said(notes, 2).startswith("survivorship: 1 of 2 lines not")


def test_set_gap_judges_overnight_and_same_day_on_his_lines(tmp_path: Path) -> None:
    """His card (29 Nov, O158): set GAP is his lines the store holds, in his order; row 101's
    overnight baseline and the same-day holding on each, priced after costs and judged by the
    first rung's rule whole, in-sample beside out-of-sample, by weekday and by ADX regime, every
    trade once on one side of each split, and every side judged entered as a trial."""
    from test_lab_ladder import NOISE, _door
    from test_lab_rung import _walk

    nvda, mu = (next(x for x in universe.WATCHLIST if x.symbol == s) for s in ("NVDA", "MU"))
    with bars.writing(tmp_path / bars.LIVE) as opened:  #: his two, and a line that is not his
        for line in (mu, universe.UNIVERSE[0], nvda):
            opened.days(line, NOISE[:3])
    assert ladder_set_gap.his(tmp_path) == (nvda, mu)  #: his order, never the store's
    book = {x: _walk(n, 0, days=1500) for n, x in ((3, nvda), (4, mu))}
    book = {x: tuple(replace(b, volume=10**6) for b in walk) for x, walk in book.items()}
    pounds = {b.day: Decimal("0.8") for walk in book.values() for b in walk}
    amd = next(x for x in universe.WATCHLIST if x.symbol == "AMD")  #: held, with no bar: FAULT
    said = ladder_set_gap.gap(tmp_path, _door(book | {amd: ()}), pounds, (nvda, mu, amd))
    path = tmp_path / "ladder" / "sets" / "GAP.md"
    count = trials.count(tmp_path / "ladder" / "GAP.trials.jsonl", ladder_set_gap.GAP_SET.question)
    assert said == f"SET GAP: 6 cells on 3 lines, FAULT 2, {count} trials, table {path}"
    table = path.read_text("utf-8")
    assert count == table.count("\n| ") - 4 >= 4 * 10 and "RESEARCH ONLY" in table
    assert table.count("| AMD | FAULT: same_day_baseline on AMD on US, ") == 1
    for rule, symbol in itertools.product(ladder_set_gap.NIGHT_AND_DAY, ("NVDA", "MU")):
        for side in ("whole", "in-sample", "out-of-sample", "Mon", "Fri", "trend", "range"):
            assert f"| {rule} | {symbol} | {side} | " in table
    ten = Decimal(10)  #: highs and lows that zig-zag: no direction, a range from Wilder's first ADX
    zig = [
        Bar(date(2020, 1, 1) + timedelta(n), ten, ten + 1 - n % 2, ten - 1 - n % 2, ten, 1)
        for n in range(40)
    ]
    assert list(ladder_set_gap._trending(zig).values()) == ["no ADX yet"] * 27 + ["range"] * 13
    wholes = []  #: every trade once on one side of each split; a night never priced as a day
    for rule in ladder_set_gap.NIGHT_AND_DAY:
        split = ladder_set_gap.sides(Cell(rule, nvda, START, END), book[nvda], pounds)
        sums = {sum(len(split.get(s, [])) for s in group) for group in ladder_set_gap.SPLITS}
        assert len(sums) == 1 and sums.pop() > 1000
        wholes.append(split["whole"])
    assert len(wholes[0]) == len(wholes[1]) and wholes[0] != wholes[1]


def test_the_ladder_door_has_no_second_home_for_the_grids_transfer_study() -> None:
    """The grid's study is read from its own file, never re-told: the door has no `transfer` set."""
    assert "transfer" not in ladder_sets.SETS
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("lab.ladder_set_transfer")


def test_a_rule_no_set_can_pool_is_named_with_the_reason_the_code_gives() -> None:
    from lab import ladder_set_tens

    placed, named = ladder_set_tens.placeable()
    assert set(named) == {
        "mansfield_rs_momentum",
        "zweig_breadth_thrust",
        "vwap_mean_revert",
        "triple_ema_stack",
        *ladder_set_tens.VIDEO,
    }
    assert "ratio" in named["mansfield_rs_momentum"] and "breadth" in named["zweig_breadth_thrust"]
    assert "daily set" in named["vwap_mean_revert"] and "SIMPLE" in named["triple_ema_stack"]
    assert len(placed) == 20 and not set(placed) & set(named)
    assert not set(placed) & {"overnight_baseline", "same_day_baseline", "faber_tactical"}
    assert [len(t) for t in ladder_set_tens.tens()] == [10, 10]
    assert sum(ladder_set_tens.tens(), ()) == placed


def test_the_three_tens_are_sets_of_the_ladders_door_each_told_and_in_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from lab import ladder_set_tens

    words = list(ladder_sets.SETS)
    assert words[words.index("") + 1 :].index("ten1") < words[words.index("") + 1 :].index("ten2")
    assert "ten3" not in words and words.index("ten1") > 0
    seen = list[tuple[object, ladder.Plan]]()

    def fake(*_: object, rules: object, plan: ladder.Plan, **__: object) -> str:
        seen.append((rules, plan))
        return f"SET {plan.tag}: stub"

    monkeypatch.setattr(ladder_set_tens, "epon", fake)
    monkeypatch.setattr(history_bars, "pounds", lambda _: {})
    monkeypatch.setattr(history_bars, "lines", lambda _: ())
    for word, n in (("ten1", 1), ("ten2", 2)):
        one = ladder_sets.SETS[word]
        assert one.told and one.plan is not None and one.plan.pooled
        assert one.judge(tmp_path) == f"SET TEN{n}: stub"
    assert [s[0] for s in seen] == list(ladder_set_tens.tens())
    assert [s[1].tag for s in seen] == ["TEN1", "TEN2"]


def test_the_door_given_simple_judges_only_the_rules_weather_names_under_its_own_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from lab import ladder_set_simple

    seen = list[tuple[object, ladder.Plan]]()

    def fake(*_: object, rules: object, plan: ladder.Plan, **__: object) -> str:
        seen.append((rules, plan))
        return f"SET {plan.tag}: stub"

    monkeypatch.setattr(ladder_set_epon, "epon", fake)
    monkeypatch.setattr(history_bars, "pounds", lambda _: {})
    monkeypatch.setattr(history_bars, "lines", lambda _: ())
    monkeypatch.setattr(ladder_set_simple, "WEATHER", {"triple_ema_stack": "up"})
    assert ladder_sets.SETS["simple"].plan is ladder_set_simple.SIMPLE
    assert ladder_set_simple.SIMPLE.pooled
    assert ladder_sets.SETS["simple"].judge(tmp_path) == "SET SIMPLE: stub"
    assert seen == [(("triple_ema_stack",), ladder_set_simple.SIMPLE)]
    with pytest.raises(SystemExit, match="simple"):
        ladder_sets.main({"KESTREL2_DATA": str(tmp_path)}, ["nonsense"])
    capsys.readouterr()


def test_every_catalogue_rule_stands_in_one_set_of_at_most_ten() -> None:
    from lab import ladder_set_tens, rulebook
    from lab.ladder_epon import eponymous
    from lab.ladder_set_gap import NIGHT_AND_DAY

    everything = list(rulebook.specs())
    placed, named = ladder_set_tens.placeable()
    tens = ladder_set_tens.tens()
    homes = [*eponymous(), *NIGHT_AND_DAY, *placed, *named]
    assert sorted(homes) == sorted(set(homes)) and set(homes) == set(everything)
    assert all(0 < len(t) <= ladder_set_tens.SIZE for t in tens)
    assert all(why for why in named.values())
    for n in range(len(tens)):
        assert ladder_sets.SETS[f"ten{n + 1}"].plan is ladder_set_tens.PLANS[n]
    assert f"ten{len(tens) + 1}" not in ladder_sets.SETS


def test_the_old_power_curve_is_no_set_the_ladder_offers() -> None:
    """PLUMB 1a: the curve that planted two lines alone is gone, and asking for it is refused; the
    strengths he asked for are planted by the new ladder's own simulator."""
    assert "power" not in ladder_sets.SETS
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("lab.power")


def test_a_video_rule_is_in_no_numbered_ten_and_is_named_for_a_set_of_its_own() -> None:
    from lab import ladder_set_tens

    placed, named = ladder_set_tens.placeable()
    assert set(ladder_set_tens.VIDEO) == {"video_donchian_20", "video_ema_cross_9_21"}
    for rule in ladder_set_tens.VIDEO:
        assert rule not in sum(ladder_set_tens.tens(), ()) and "set of its own" in named[rule]
    assert [len(t) for t in ladder_set_tens.tens()] == [10, 10] and "ten3" not in ladder_sets.SETS
