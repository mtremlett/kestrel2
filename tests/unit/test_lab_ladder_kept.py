"""The ladder's results file is opened once to compact it and once to read every row, whatever
its cells: EPON's 41,200 cells were one open each (pattern 26)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import IO, Any

import numpy as np
import pytest
from test_lab_ladder import (
    AAPL,
    EDGE,
    ISF,
    NOISE,
    RULES,
    SPY,
    VUSA,
    _door,
    _file,
    _rows,
    _set,
)

from desk.command import CAPITAL
from lab import cell, folds, ladder, ladder_kept, ladder_parts, tape, trials
from lab.batch import Bars
from lab.cell import Cell


@pytest.mark.parametrize("cells", [3, 300])
def test_compacting_the_results_file_opens_it_once_whatever_the_cells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cells: int
) -> None:
    file = tmp_path / "set.jsonl"
    old = [{"cell": [str(c)], "n": n} for n in range(3) for c in range(cells)]
    file.write_bytes(b"".join(json.dumps(r).encode() + b"\n" for r in old) + b'{"cell": ["cut')
    kept = ladder_kept.Kept(file)
    last = [kept.get(k) for k in kept.at]
    opened: list[Path] = []
    real = Path.open

    def counted(self: Path, *args: Any, **kwargs: Any) -> IO[Any]:
        opened.append(self)
        return real(self, *args, **kwargs)  # type: ignore[no-any-return]

    monkeypatch.setattr(Path, "open", counted)
    kept.compact()
    assert opened.count(file) == 1  #: read once; its index rebuilt from what was written
    assert list(kept.rows()) == last and opened.count(file) == 2  #: every row, one open
    monkeypatch.undo()
    again = ladder_kept.Kept(file)
    assert (again.at, again.end, again.lines) == (kept.at, kept.end, cells)
    assert file.read_bytes().count(b"\n") == cells and len(file.read_bytes()) == kept.end


def test_a_grown_register_and_a_changed_later_rung_judge_no_first_rung_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book, todo, now = {VUSA: EDGE, ISF: NOISE}, _set(VUSA, ISF), datetime(2026, 12, 12, tzinfo=UTC)
    calls: list[str] = []
    real = tape.remembered

    def counted(text: str, judge: Any) -> Any:
        def asked() -> Any:
            calls.append(next(s for s in ("VUSA", "ISF", "AAPL") if s in text.splitlines()[3]))
            return judge()

        return real(text, asked)

    monkeypatch.setattr(tape, "remembered", counted)
    ladder.run(tmp_path / "first", _door(book), {}, todo, lambda: now)
    assert sorted(calls) == ["ISF", "VUSA"]
    calls.clear()
    monkeypatch.setitem(cell.RUNGS, "lab.rung_costs", "a later rung, edited")  #: every key moves
    more = _set(VUSA, ISF, AAPL)  #: the register grows by one trial: the count moves too
    ladder.run(tmp_path / "first", _door(book), {}, more, lambda: now)
    assert calls == []
    ladder.run(tmp_path / "bare", _door(book), {}, more, lambda: now)  #: a pass that kept nothing
    assert sorted(calls) == ["ISF", "VUSA"]
    assert _rows(tmp_path / "first")[-3:] == _rows(tmp_path / "bare")[-3:]
    calls.clear()
    book[ISF] = (*NOISE[:100], replace(NOISE[100], volume=7), *NOISE[101:])
    ladder.run(tmp_path / "first", _door(book), {}, more, lambda: now)
    assert calls == ["ISF"]  #: one line's bar changed: that line alone


def test_a_rule_edited_judges_again_only_its_own_cells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = {VUSA: EDGE, ISF: NOISE}
    todo = [Cell(r, line, ladder.START, ladder.END) for r in RULES for line in book]
    at = datetime(2026, 11, 14, tzinfo=UTC)
    assert "4 judged now" in ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    real = tape.rule_code
    edited = lambda rule: "edited" if rule == RULES[0] else real(rule)  # noqa: E731
    monkeypatch.setattr(tape, "rule_code", edited)
    said = ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    assert "2 judged now, 2 kept from before" in said
    assert [r["cell"][0] for r in _rows(tmp_path)[4:]] == [RULES[0]] * 2


def test_a_cells_key_names_the_numpy_version_and_keeps_its_trials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bootstrap rung draws with numpy, so another numpy judges again; the trials stay
    in the key, as the luck rung corrects for them (B6, DECISIONS 29 Nov)."""
    book, todo = {VUSA: EDGE, ISF: NOISE}, _set(VUSA, ISF)
    at = datetime(2026, 11, 14, tzinfo=UTC)
    assert "2 judged now" in ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    assert "0 judged now, 2 kept" in ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    monkeypatch.setattr(np, "__version__", "0.0.0")
    assert "2 judged now, 0 kept" in ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    assert [row["trials"] for row in _rows(tmp_path)] == [2, 2, 2, 2]


def test_a_run_skips_what_is_kept_and_judges_again_only_what_has_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book, todo = {VUSA: EDGE, ISF: NOISE}, _set(VUSA, ISF)
    start = datetime(2026, 11, 14, tzinfo=UTC)
    tick = iter(start + timedelta(hours=n) for n in range(100))  #: each run an hour on

    def run(home: Path, bars: Bars, pounds: Mapping[date, Decimal], todo: list[Cell]) -> str:
        at = next(tick)
        return ladder.run(home, bars, pounds, todo, lambda: at)

    run(tmp_path, _door(book), {}, todo)
    kept = _file(tmp_path).read_bytes()
    assert "0 judged now, 2 kept from before" in run(tmp_path, _door(book), {}, todo)
    _file(tmp_path).write_bytes(kept + b'{"set": 1, "cel')  #: a stop cut a line short
    run(tmp_path, _door(book), {}, todo)
    assert _file(tmp_path).read_bytes() == kept
    #: one bar of the market mended: both cells stand on it, and each has a new last line
    book[ISF] = (*NOISE[:100], replace(NOISE[100], volume=7), *NOISE[101:])
    assert "2 judged now, 0 kept" in run(tmp_path, _door(book), {}, todo)
    rows = _rows(tmp_path)
    assert [row["cell"][1] for row in rows] == ["VUSA", "ISF", "VUSA", "ISF"]
    assert (
        rows[0]["key"] != rows[2]["key"] and rows[0]["rungs"]["first"] == rows[2]["rungs"]["first"]
    )
    #: the set grown by a dollar line with no bars: three trials now, so all are judged again;
    #: the one that cannot be is kept with its reason and its try time, tried an hour on
    more = _set(VUSA, ISF, AAPL)
    said = run(tmp_path, _door(book), {}, more)
    assert "against 3 trials: 2 judged now, 0 kept from before, 1 could not be judged" in said
    assert "0 judged now, 2 kept from before, 1 could" in run(tmp_path, _door(book), {}, more)
    assert [row["trials"] for row in _rows(tmp_path)] == [2, 2, 2, 2, 3, 3, 3, 3]
    assert _rows(tmp_path)[-1]["error"].startswith("Stale") and "key" not in _rows(tmp_path)[-1]
    #: its bars found, and the pound's rate missing on one planted day: a named gap in that
    #: cell's reason, kept under its key, never a FAULT nor a refused set; the day filled, judged
    book |= {AAPL: EDGE, SPY: NOISE}
    pounds = {bar.day: Decimal("0.8") for bar in EDGE}
    gap = pounds.pop(EDGE[50].day)
    assert "2 kept from before, 1 could not" in run(tmp_path, _door(book), pounds, more)
    row = _rows(tmp_path)[-1]
    assert row["error"].startswith("ValueError: a gap in the pound's rates") and "key" in row
    assert f"no rate of pounds per USD to price {EDGE[50].day}" in row["error"]
    assert "rungs" not in row and len(_rows(tmp_path)) == 9
    pounds[EDGE[50].day] = gap
    said = run(tmp_path, _door(book), pounds, more)
    #: the dollar line joins its rule's pooled folds, so the two pound lines are judged again too
    assert "3 judged now, 0 kept from before, 0 could" in said
    assert _rows(tmp_path)[-1]["answer"] == "THIN" and len(_rows(tmp_path)) == 12
    #: a dearer dollar on one day is another price, in the folds of all three
    pounds[EDGE[50].day] = Decimal("0.9")
    assert "3 judged now, 0 kept" in run(tmp_path, _door(book), pounds, more)
    assert "0 judged now, 3 kept" in run(tmp_path, _door(book), pounds, more)
    monkeypatch.setattr(ladder, "CAPITAL", CAPITAL * 2)  #: a bigger pot is another key
    assert "3 judged now, 0 kept" in run(tmp_path, _door(book), pounds, more)


def test_every_trial_is_counted_before_any_is_run_and_the_count_never_begins_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    register = tmp_path / "ladder" / "set1.trials.jsonl"
    register.parent.mkdir()  #: a first run stopped before its register was whole begins again
    register.with_suffix(".new").write_bytes(trials.HEAD)
    clock, todo = [datetime(2026, 11, 14, 12, 0, tzinfo=UTC)], _set(VUSA, ISF)
    said = ladder.run(tmp_path, _door({}), {}, todo, lambda: clock[0])
    assert "against 2 trials: 0 judged now, 0 kept from before, 2 could not be judged" in said
    assert trials.count(register, ladder.QUESTION) == 2
    #: a line too short to have made a trade waits on its history: with nothing changed it is
    #: never appended again, however long on, and the moment its bars differ it is judged
    short = _door({VUSA: EDGE[:1], ISF: NOISE})
    clock[0] += timedelta(minutes=30)
    ladder.run(tmp_path, short, {}, todo, lambda: clock[0])
    waits = _rows(tmp_path)[2]
    assert "waits on 452" in waits["error"] and "answer" not in waits and "key" in waits
    clock[0] += timedelta(hours=2)
    before = _file(tmp_path).read_bytes()
    ladder.run(tmp_path, short, {}, todo, lambda: clock[0])
    assert (
        _file(tmp_path).read_bytes() == before
        and len(_rows(tmp_path)) == 4
        and _rows(tmp_path)[2] == waits
    )
    ladder.run(tmp_path, _door({VUSA: EDGE, ISF: NOISE}), {}, todo, lambda: clock[0])
    #: both are judged again, for their rule's lines are not as they were: the edge, with
    #: 6 or 7 trades a year pooled over two lines, is too thin to say; the noise fails
    assert [row["answer"] for row in _rows(tmp_path)[-2:]] == ["THIN", "FAIL"]
    holed = NOISE[:4] + NOISE[5:]  #: the market missing Tuesday 5 January 2010, a session
    with pytest.raises(
        folds.Gaps, match="^1 gap in the set's inputs.* ISF has no bar on 2010-01-05"
    ):
        ladder.run(tmp_path / "holed", _door({VUSA: EDGE, ISF: holed}), {}, todo)
    assert not (tmp_path / "holed").exists()  #: refused before its register or a row
    #: a cell with a rung FAULT is a fault; over 1% of the cells and the table is withheld
    ok, bad = {"rungs": {"first": ["WEAK", ""]}}, {"rungs": {"folds": ["FAULT", "no years"]}}
    assert (
        ladder_parts.faults([ok] * 99 + [bad])[1] and not ladder_parts.faults([ok] * 98 + [bad])[1]
    )
    notes = ladder_parts.faults([ok] * 98 + [bad])[0]
    assert notes[-1] == "NOT PUBLISHED: 1 of 99 cells FAULT, 99 judged"
    register.unlink()  #: results with no register beside them: refused, never counted anew
    with pytest.raises(FileNotFoundError, match="no register of trials"):
        ladder.run(tmp_path, _door({}), {}, _set(VUSA, ISF))
    monkeypatch.setitem(cell.RUNGS, "lab.ladder", "edited since")
    with pytest.raises(RuntimeError, match="code on disk has changed"):
        ladder.run(tmp_path, _door({}), {}, _set(VUSA))


def test_a_cells_verdict_counts_its_rules_whole_family_and_is_judged_again_when_it_grows(
    tmp_path: Path,
) -> None:
    #: easing 1 (R-RUNNER-225): the luck correction counts every trial of the rule in every
    #: register of the ladder's folder, an abandoned set's variants among them and no other
    #: rule's; the set's own count stands beside it, and a family that grows is a new key
    old, question = tmp_path / "ladder" / "abandoned.trials.jsonl", "an abandoned set"
    old.parent.mkdir()
    trials.start(old)
    trials.ask(old, question)
    grid = [f"breakout_20_10[entry.n={n}]" for n in (10, 30)]
    trials.enter(old, question, [*grid, "trend_50_200 on another line"])
    book, todo = _door({VUSA: EDGE, ISF: NOISE}), _set(VUSA, ISF)
    ladder.run(tmp_path, book, {}, todo)
    won = _rows(tmp_path)[0]
    assert won["trials"] == 2, "the set's own count, as before"
    assert "times 4 trials of the breakout_20_10 family" in won["rungs"]["luck"][1]
    assert "0 judged now, 2 kept" in ladder.run(tmp_path, book, {}, todo)
    trials.enter(old, question, ["breakout_20_10[entry.n=50]"])
    assert "2 judged now, 0 kept" in ladder.run(tmp_path, book, {}, todo)
    assert "times 5 trials of the breakout_20_10 family" in _rows(tmp_path)[2]["rungs"]["luck"][1]
