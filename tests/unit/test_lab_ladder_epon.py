"""The ladder's set EPON: each eponymous rule reproduced and judged on every line the store holds,
and a results table written with every column, labelled PRE-REVIEW."""

from __future__ import annotations

import importlib
import json
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_ladder import EDGE, ISF, NOISE, VUSA, _door, eased_off  # noqa: F401 - used by name
from test_lab_reproduce import AAPL, AT_CLOSE, DAYS, _figure
from test_lab_reproduce import _bars as _author

import desk
from desk import bars, strategy
from desk.lines import LINES, POUND
from desk.store import Bar
from lab import (
    batch,
    cell,
    grid,
    history_bars,
    ladder,
    ladder_epon,
    ladder_pool,
    ladder_set_epon,
    ladder_set_lev,
    published,
    reproduce,
    rulebook,
    universe,
    verdict,
)
from lab.cell import Cell
from lab.published_epon import EPONYMOUS_PUBLISHED
from lab.reproduce import Fill
from lab.spec import Reads

SGLN = next(line for line in LINES if line.symbol == "SGLN")  #: the planted author's market
RULES = ("planted_breakout", "planted_trend")  #: two rules planted, each an old one by a new name


@pytest.mark.usefixtures("eased_off")  #: its want is the off ladder's rows, with no placebo rung
def test_the_set_reproduces_each_rule_judges_it_on_every_line_and_writes_the_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for new, old in zip(RULES, ("breakout_20_10", "trend_50_200"), strict=True):
        monkeypatch.setitem(strategy.STRATEGIES, new, strategy.STRATEGIES[old])
        monkeypatch.setitem(grid.RULES, new, grid.RULES[old])
        monkeypatch.setitem(published.PUBLISHED, new, published.PUBLISHED[old])
    #: the first rule has one, the second none; the author's market from bar 20 alone, warmed by
    #: a line held at twice its price: the ladder hands the warm line's bars from the same door
    figure = replace(_figure(Fill.CLOSE, *AT_CLOSE), strategy=RULES[0], line=SGLN)
    figure = replace(figure, start=DAYS[20], warm=AAPL)
    monkeypatch.setattr(reproduce, "FIGURES", (figure,))
    monkeypatch.setattr(reproduce, "KNOWN", figure.strategy)  #: the table publishes behind it
    two = [
        replace(b, open=2 * b.open, high=2 * b.high, low=2 * b.low, close=2 * b.close)
        for b in _author()
    ]
    book = {VUSA: EDGE, ISF: NOISE, SGLN: _author()[20:], AAPL: two}
    clock = lambda: datetime(2026, 11, 14, tzinfo=UTC)  # noqa: E731
    said = ladder_set_epon.epon(tmp_path, _door(book), {}, [VUSA, ISF, SGLN], clock, RULES)
    table = tmp_path / "ladder" / "sets" / "EPON.md"
    assert said.splitlines()[-1] == f"SET EPON: 2 rules, 0 passed, table {table}"
    assert said.splitlines()[-2].startswith("tapes on disk: ") and " 0 files" not in said
    assert "- reproduced: the author's result, a planted author" in table.read_text("utf-8")
    data = json.loads(table.with_suffix(".json").read_text())
    assert (data["status"], data["trials"], [r["rule"] for r in data["rules"]]) == (
        "PRE-REVIEW",
        6,  #: six cells, a fold being no trial
        list(RULES),
    )
    made, plain = data["rules"]
    for rule in data["rules"]:  #: every line, the one that cannot yet be judged with its reason
        assert [c["cell"][1] for c in rule["cells"]] == ["VUSA", "ISF", "SGLN"]
        assert {c["trials"] for c in rule["cells"]} == {6} and "TooYoung" in rule["cells"][2][
            "error"
        ]
    vusa, plain_vusa = made["cells"][0], plain["cells"][0]
    assert "reproduced: the author's result, a planted author" in vusa["reproduction"][0]
    assert "against the author's 2" in vusa["reproduction"][0] and "reproduce" not in vusa["unrun"]
    assert (
        "reproduction" not in plain_vusa
        and set(plain_vusa["unrun"]) == set(verdict.POOL_ASKS)  #: the pool is judged, not the line
        and plain_vusa["rungs"]["reproduce"][1].startswith(verdict.DETERMINED)
    )
    assert "answer" not in plain_vusa  #: a pooled line is answered by its pool, never alone
    assert set(plain_vusa["rungs"]) >= {
        "first",
        "luck",
        "market",
    }
    md = table.read_text()
    head = "| rule | line | venue | answer | rungs | trials | holding | "
    head += "reproduction | goes forward |"
    assert md.startswith("# SET EPON - PRE-REVIEW") and md.count(head) == 2
    assert "first PASS:" in md and "no author's figure" in md
    assert (
        "plateau UNRUN"
        not in md.replace(f"plateau UNRUN: {verdict.FIRST_FAILED}", "").replace(
            "plateau UNRUN: not asked: the pool is judged", ""
        )
        and "plateau " in md
    )  #: L17: the verdict builds its own
    assert "goes forward" in md and ": 0 of 3 lines go forward" in md


def test_set_lev_judges_its_declared_trend_rules_on_the_leveraged_lines_only_in_its_own_register(
    tmp_path: Path,
) -> None:
    assert (
        set(ladder_set_lev.TREND) <= set(ladder_epon.eponymous()) and len(ladder_set_lev.TREND) == 6
    )
    held = ladder_set_lev.leveraged(LINES)
    assert {line.symbol for line in held} == {"3LGO", "2MU", "5QQQ"}
    clock = lambda: datetime(2026, 11, 14, tzinfo=UTC)  # noqa: E731
    rules = ladder_set_lev.TREND[:1]
    said = ladder_set_epon.epon(
        tmp_path, _door({}), {}, held[:2], clock, rules, plan=ladder_set_lev.LEV
    )
    table = tmp_path / "ladder" / "sets" / "LEV.md"
    assert said.splitlines()[-1] == f"SET LEV: 1 rules, 0 passed, table {table}"
    assert json.loads(table.with_suffix(".json").read_text())["trials"] == 2  #: not EPON's family
    assert (tmp_path / "ladder" / "LEV.trials.jsonl").is_file()
    assert not (tmp_path / "ladder" / "EPON.trials.jsonl").exists()


@pytest.mark.usefixtures("eased_off")
def test_a_pooled_sets_rule_answers_do_not_move_when_its_lines_are_asked_less(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert ladder_set_epon.EPON.pooled and ladder_set_lev.LEV.pooled
    monkeypatch.setitem(strategy.STRATEGIES, RULES[0], strategy.STRATEGIES["breakout_20_10"])
    monkeypatch.setitem(grid.RULES, RULES[0], grid.RULES["breakout_20_10"])
    monkeypatch.setitem(published.PUBLISHED, RULES[0], published.PUBLISHED["breakout_20_10"])
    book = {VUSA: EDGE, ISF: NOISE}
    clock = lambda: datetime(2026, 11, 14, tzinfo=UTC)  # noqa: E731
    answers = {}
    for pooled in (False, True):
        plan = replace(ladder_set_epon.EPON, pooled=pooled)
        home = tmp_path / str(pooled)
        ladder_set_epon.epon(home, _door(book), {}, [VUSA, ISF], clock, RULES[:1], plan=plan)
        data = json.loads((home / "ladder" / "sets" / "EPON.json").read_text())
        answers[pooled] = [c["rungs"] for c in data["rules"][0]["cells"]]
    for asked, whole in zip(answers[True], answers[False], strict=True):
        assert asked and asked == {
            k: whole[k] for k in asked
        }, "an answer a pooled line gives moved"


def test_the_desks_folder_is_the_one_list_a_new_file_is_taken_and_keyed_a_bare_one_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new eponymous file in the folder is imported, with no edit to the
    ladder; one that names its rules in no EPONYMOUS is refused, by name."""
    monkeypatch.setattr(desk, "__path__", [*desk.__path__, str(tmp_path)])
    monkeypatch.setattr(sys, "modules", dict(sys.modules))  #: the planted files leave no trace
    importlib.invalidate_caches()
    bare = tmp_path / "empty.toml"
    bare.write_text("")
    planted = tmp_path / "eponymous_planted.py"
    planted.write_text("class X: ...\nEPONYMOUS = {'planted_x': X}")
    assert ladder_epon.eponymous(tmp_path, bare) == ("planted_x",)
    (tmp_path / "eponymous_bare.py").write_text("X = 1")
    with pytest.raises(ValueError, match="desk.eponymous_bare names its rules in no EPONYMOUS"):
        ladder_epon.eponymous(tmp_path, bare)


def test_the_set_from_the_specs_matches_the_python_rules_beside_rows_whose_file_is_gone(
    tmp_path: Path,
) -> None:
    """The specs are read beside the Python rules: the same names give the same rows (the family's
    size aside), and a catalogue row whose Python file is gone is still judged, through its spec."""
    empty = tmp_path / "empty.toml"
    empty.write_text("")
    python, both = ladder_epon.eponymous(book=empty), ladder_epon.eponymous()
    assert both[: len(python)] == python
    assert set(rulebook.specs()) - set(both) == _left()
    assert set(both) - set(python) == set(rulebook.specs()) - set(python) - _left()
    clock = lambda: datetime(2026, 11, 14, tzinfo=UTC)  # noqa: E731
    rows = []
    for home, rules in ((tmp_path / "a", python), (tmp_path / "b", both)):
        todo = [Cell(rule, VUSA, ladder.START, ladder.END) for rule in rules]
        ladder.run(home, _door({VUSA: EDGE}), {}, todo, clock, ladder_set_epon.EPON)
        rows.append(
            [json.loads(x) for x in (home / "ladder" / "EPON.jsonl").read_text().splitlines()]
        )
    assert [r["cell"][0] for r in rows[1]] == list(both) and {r["trials"] for r in rows[1]} == {
        len(both)
    }
    kept = [r | {"trials": 0} for r in rows[1] if r["cell"][0] in python]
    assert kept == [r | {"trials": 0} for r in rows[0]]


def test_every_eponymous_file_of_the_real_desk_gives_a_rule_a_cell_and_a_first_rung_answer(
    tmp_path: Path,
) -> None:
    """On the real desk folder: each rule is found, makes a Cell and is judged on a tiny fixture."""
    files = sorted(Path(desk.__file__).parent.glob("eponymous_*.py"))
    found = ladder_epon.eponymous()
    assert len(files) >= 12 and len(found) >= len(files) - 1
    assert "zweig_breadth_thrust" not in found  #: it takes a breadth no store holds: left out
    todo = [Cell(rule, VUSA, ladder.START, ladder.END) for rule in found]
    clock = lambda: datetime(2026, 11, 14, tzinfo=UTC)  # noqa: E731
    short = {VUSA: EDGE[-2000:], ISF: NOISE[-2000:]}  #: five years, not seventeen
    ladder.run(tmp_path, _door(short), {}, todo, clock, ladder_set_epon.EPON)
    rows = [json.loads(x) for x in (tmp_path / "ladder" / "EPON.jsonl").read_text().splitlines()]
    assert [r["cell"][0] for r in rows] == list(found)
    #: a rule on file (lab/published_epon.py) is judged; the rest wait for the next step, and a
    #: rule with an author's figure on file for its reproduction: the author's market, unheld here
    figured = {f.strategy: f"{f.line.symbol}: no bars are held" for f in reproduce.FIGURES}
    why = {r["cell"][0]: r["error"] for r in rows if "error" in r}
    assert set(why) == set(found) - set(EPONYMOUS_PUBLISHED) | set(figured)
    assert all(figured.get(rule, "no published rule on file") in e for rule, e in why.items())


def test_a_row_that_reads_ratio_or_breadth_bars_is_left_out_of_epon_never_fed_share_prices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """B3: a cell serves a line its own prices, so a book of Mansfield's row read on own bars, on
    ratio bars and Zweig's on breadth lists the first alone; with no eponymous file in the folder
    every real row but QUARRY's and those reading other bars is listed through its spec."""
    text = rulebook.CATALOGUE.read_text(encoding="utf-8")
    ratio = text[text.index("[mansfield_rs_momentum]") : text.index("[zweig_breadth_thrust]")]
    breadth = text[text.index("[zweig_breadth_thrust]") : text.index("# QUARRY")]
    own = ratio.replace('reads = "ratio"\nindex = "SPY"\n', "")
    rows = {"own": own, "ratio": ratio, "breadth": breadth}
    book = tmp_path / "book.toml"
    book.write_text(
        "".join(r.replace(r[1 : r.index("]")], f"planted_{n}") for n, r in rows.items())
    )
    assert ladder_epon.eponymous(tmp_path, book) == ("planted_own",)
    assert set(ladder_epon.eponymous(tmp_path)) == set(rulebook.specs()) - _left()
    twin = tmp_path / "twin"  #: a Python rule beside its ratio row is left out by its row too
    twin.mkdir()
    (twin / "eponymous_twin.py").write_text("class X: ...\nEPONYMOUS = {'planted_ratio': X}")
    monkeypatch.setattr(desk, "__path__", [*desk.__path__, str(twin)])
    monkeypatch.setattr(sys, "modules", dict(sys.modules))  #: the planted file leaves no trace
    assert ladder_epon.eponymous(twin, book) == ("planted_own",)


def _left() -> set[str]:
    """The catalogue's rows never in set EPON: QUARRY's, by their mark (B6), and those reading
    bars other than their line's own, which no cell serves (B3)."""
    return {
        n
        for n, s in rulebook.specs().items()
        if s.source.startswith(ladder_epon.QUARRY) or s.reads is not Reads.OWN
    }


def test_a_line_only_the_russell_list_holds_is_never_an_epon_cell(tmp_path: Path) -> None:
    """A store holding a list line and a RUSSELL line (the grid's, #3158) gives EPON, its
    pre-flight and the sets reading `store` the list line alone: the grid's lines wait for it."""
    kept, grids = universe.UNIVERSE[0], universe.RUSSELL[0]
    day, one = ladder.END - timedelta(1), Decimal(1)
    with bars.writing(tmp_path / bars.LIVE) as opened:
        for line in (kept, grids, POUND):
            opened.days(line, [Bar(day, one, one, one, one, 0)])
    assert history_bars.lines(tmp_path) == (kept, grids)  #: the research store holds both
    assert ladder_set_epon.store(tmp_path).held == (kept,)


def test_a_ladder_run_writes_its_planned_cells_at_its_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Before the pool runs a cell, one line beside the results: run id, code sha, cells planned."""
    began = datetime(2026, 11, 14, tzinfo=UTC)
    planned = tmp_path / "ladder" / "EPON.planned.json"
    seen: list[object] = []
    monkeypatch.setattr(
        ladder_pool, "run", lambda *_, **__: seen.append(json.loads(planned.read_text()))
    )
    door, epon = _door({VUSA: EDGE, ISF: NOISE}), ladder_set_epon.EPON
    two = ladder_set_lev.TREND[:2]
    todo = [Cell(rule, line, ladder.START, ladder.END) for rule in two for line in (VUSA, ISF)]
    ladder_set_epon.pooled(lambda: door)(tmp_path, door, {}, todo, lambda: began, epon)
    keys = [[str(part) for part in batch.row(c)] for c in todo]
    assert seen == [{"run": began.isoformat(), "sha": cell.LOADED, "cells": 4, "keys": keys}]
