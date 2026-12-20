"""The trawl's pass: every setting is counted as a trial before the first cell is run."""

import gc
import json
import os
import sqlite3
import tracemalloc
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import cache, partial
from pathlib import Path
from typing import Any, NoReturn

import pytest
from test_lab_rung import POUND, _bars, _walk, line_of
from test_lab_sweep import _keep
from test_lab_trawl_board import _held, _world

from desk import bars
from desk.lines import Line
from lab import (
    batch,
    cell,
    ladder_set_trawl,
    members,
    presets,
    published,
    rulebook,
    shuffled_search,
    sweep,
    trawl,
    trawl_board,
    trials,
    tune,
)
from lab.folds import Fold, Walked
from lab.ladder_set_trawl import BOARD, TRIALS
from lab.presets import Overlay, Preset
from lab.spec import SpecRule
from lab.universe import UNIVERSE, WATCHLIST

WINDOW = (date(2020, 1, 1), date(2020, 12, 31))
ROWS = ("faber_tactical", "weinstein_stage")


def test_a_pass_enters_every_setting_as_a_trial_before_it_runs(tmp_path: Path) -> None:
    book = {name: rulebook.specs()[name] for name in ROWS}
    lines, register = UNIVERSE[:2], tmp_path / "trials.jsonl"
    seen: list[Any] = []
    trials.start(register)
    made = trawl.plan(book, presets.Preset.QUICK, lines, *WINDOW)

    def go(todo: Sequence[Line], _each: Callable[[Sequence[Line]], None]) -> tune.Report[Line]:
        seen.append({q: trials.count(register, q) for q in (f"trawl {n}" for n in ROWS)})
        seen.append(list(todo))
        return tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)  # nothing run

    for _ in range(2):  # the second pass finds the questions open and adds nothing
        trawl.run(made, presets.Preset.QUICK, register, tmp_path, tmp_path, go)
    wanted = {
        f"trawl {n}": len(presets.settings(book[n], presets.Preset.QUICK, trawl.SEED)) * 2
        for n in ROWS
    }
    assert seen[0] == wanted == seen[2]
    assert seen[1] == list(lines)


def test_a_pass_runs_the_plan_it_is_handed_made_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = {name: rulebook.specs()[name] for name in ROWS}
    lines, register = UNIVERSE[:2], tmp_path / "trials.jsonl"
    trials.start(register)
    made = trawl.plan(book, presets.Preset.QUICK, lines, *WINDOW)
    monkeypatch.setattr(trawl, "plan", partial(_raise, AssertionError("run planned again")))
    ran: list[Sequence[Line]] = []

    def go(todo: Sequence[Line], _each: Callable[[Sequence[Line]], None]) -> tune.Report[Line]:
        ran.append(todo)
        return tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)

    trawl.run(made, presets.Preset.QUICK, register, tmp_path, tmp_path, go)
    assert ran == [list(made.cells)]
    assert {q: trials.count(register, q) for q in made.trials} == {
        q: len(names) for q, names in made.trials.items()
    }


def test_a_lost_register_beside_kept_runs_is_never_begun_again(tmp_path: Path) -> None:
    (tmp_path / "kept" / "standard").mkdir(parents=True)
    (tmp_path / "kept" / "standard" / "AAA.jsonl").write_text("{}\n")
    folders = [str(tmp_path / n) for n in ("store", "kept", "data")]
    with pytest.raises(RuntimeError, match="earlier runs"):
        trawl.main(["quick", *folders])


def test_a_pass_reports_cells_per_second_and_its_eta(tmp_path: Path) -> None:
    progress = tmp_path / "quick.progress"
    progress.mkdir()
    (progress / "start").touch()
    os.utime(progress / "start", (1000.0, 1000.0))
    one, two = Line("AAA", "US", "USD", 1), Line("BBB", "US", "USD", 1)
    first = trawl.tick(progress, one, 10, 1010.0, 36000)  # 10 cells in 10 s: 1 a second
    again = trawl.tick(progress, one, 10, 1010.0, 36000)  # a re-run ticker counts once
    second = trawl.tick(progress, two, 40, 1050.0, 36000)  # 50 in 50 s: 35950 left, 9.99 h
    assert first == again == "trawl quick: 10/36000 cells, 1.00 cells/s, 10.0 h left"
    assert second == "trawl quick: 50/36000 cells, 1.00 cells/s, 10.0 h left"
    assert trawl.hours_left(0, 100, 5.0) is None


def test_a_finished_pass_writes_the_board_the_ladder_reads(tmp_path: Path) -> None:
    book = {
        r: rulebook.specs()[r] for r in ("kell_breakout", "zweig_breadth_thrust")
    }  #: unpublished
    lines, register, kept = (line_of("VUSA"), line_of("ISF")), tmp_path / TRIALS, tmp_path / "quick"
    earns = _walk(7, 0.012)
    window, read = (earns[0].day, earns[-1].day), (lambda _line: earns)
    planned = trawl.plan(book, Preset.QUICK, lines, *window)
    made = planned.cells
    trials.start(register)

    def go(_todo: Sequence[Line], _each: Callable[[Sequence[Line]], None]) -> tune.Report[Line]:
        for (
            line,
            cells,
        ) in (
            made.items()
        ):  # as the workers keep them; ISF's second setting, under its own exit, fails
            sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
            batch.run(cells, read, sweep.journal(kept, line))
        failed = {"cell": batch.row(made[lines[1]][len(Overlay)]), "error": "no bar"}
        with sweep.journal(kept, lines[1]).open("a", encoding="utf-8") as journal:
            journal.write(json.dumps(failed) + "\n")
        return done

    done: tune.Report[Line] = tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)
    trawl.run(planned, Preset.QUICK, register, tmp_path, tmp_path, go)
    first, _, rerun, _ = judging = trawl.judging(read, POUND)  # the desk's own, on the walk
    taken = {f"{line.symbol}.{line.venue}" for line in lines}  #: the lines set TRAWL's store holds
    said = trawl.board(book, made, register, kept, judging, (), taken, holding=_held)
    board = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))
    assert [(w["line"], w["setting"]) for w in board["generic"]] == [
        ("ALL", ["20", "10"])
    ]  # no fold read
    assert board["winners"] == [], "every setting passes the first rung, its worst fold is thin"
    assert [(r["line"], r["reason"][:16]) for r in board["refused"]] == [
        ("VUSA.LSE", "worst fold THIN,"), ("VUSA.LSE", "the first rung c"),
        ("ISF.LSE", "1 of 9 settings "), ("ISF.LSE", "the first rung c"),
        ("ALL", "the first rung c")]  # fmt: skip
    assert said.startswith("trawl board: 1 winners, 5 refused, 0 faulted, 1 cells failed;")

    for fault in (sqlite3.OperationalError("database is locked"), FileNotFoundError("no bar")):
        broke = partial(_raise, fault)  # the store refuses mid-walk: one row's fault, named
        said = trawl.board(
            book, made, register, kept, (first, broke, rerun, judging[3]), (), taken, holding=_held
        )
        assert said.startswith(
            "trawl board: 0 winners, 4 refused, 2 faulted, 1 cells failed;"
        )  # ISF's stop surfaces reach the walk too
    once = first(cell.run(made[lines[0]][4], earns))
    again = rerun(once)
    assert (again.trades, again.t) == (once.trades, once.t) and once.passed, "the engine again"
    later = (window[0], window[1] + timedelta(1))  # a pass over a later end, its trials entered
    later_plan = trawl.plan(book, Preset.QUICK, lines, *later)
    trawl.run(later_plan, Preset.QUICK, register, tmp_path, tmp_path, lambda *_: done)

    def passes(record: Any) -> Any:  # every setting passes, so a winner is crowned
        return _world(record.key.cell.line.symbol, 0.0008, 0, record.key.cell.strategy)

    crowned = (passes, _walked, lambda v: v, lambda _lines: (_walked, lambda v: v))
    said = trawl.board(
        book, made, register, kept, crowned, (), {"ISF.LSE"}, holding=_held
    )  # VUSA's untaken
    assert (
        said.startswith(
            "trawl board: 2 winners"
        )  # ISF wins on a stop (its own exit lacks a setting), and the pooled row
        and trawl.UNTAKEN in (tmp_path / BOARD).read_text()
    )
    trawl.board(book, made, register, kept, crowned, (), taken, holding=_held)
    won = ladder_set_trawl.winners(tmp_path)  # set TRAWL counts both passes, and takes it
    assert [w.line for w in won] == ["VUSA.LSE", "ISF.LSE"] and ladder_set_trawl.entered(
        tmp_path, won
    ) > 0
    assert ladder_set_trawl.cells(won, lines, members.RECORDS)  # its store holds the line


def test_a_line_whose_worker_died_is_a_named_fault_and_the_board_is_written(
    tmp_path: Path,
) -> None:
    book = {name: rulebook.specs()[name] for name in ROWS}
    lines, register = UNIVERSE[:2], tmp_path / TRIALS
    made = trawl.plan(book, Preset.QUICK, lines, *WINDOW).cells
    trials.start(register)
    died = lines[:1]
    judging = trawl.judging(lambda _l: (), POUND)
    said = trawl.board(book, made, register, tmp_path, judging, died, (), holding=_held)
    assert said.startswith("trawl board: 0 winners, 4 refused, 2 faulted")  # the other line judged
    board = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))
    on = f"{died[0].symbol}.{died[0].venue}"
    other = f"{lines[1].symbol}.{lines[1].venue}"
    assert {r["line"] for r in board["refused"]} == {on, "ALL", other}
    assert [r["reason"] for r in board["refused"] if r["line"] == on] == [
        f"{trawl.FAULT}its worker died running it alone"
    ] * len(ROWS)


def _walked(v: Any) -> Walked[Any]:
    return Walked((Fold(v, v),))


def _raise(error: Exception, _: object) -> NoReturn:
    raise error


def test_the_board_reads_each_lines_journal_once_whatever_its_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = {name: rulebook.specs()[name] for name in ROWS}  #: two rows the first rung judges
    lines, register = UNIVERSE[:2], tmp_path / TRIALS
    made = trawl.plan(book, Preset.QUICK, lines, *WINDOW).cells
    judging, read, rows = trawl.judging(lambda _line: (), POUND), list[Path](), batch.rows
    trials.start(register)

    def counted(journal: Path) -> list[dict[str, Any]]:
        read.append(journal)
        return rows(journal)

    monkeypatch.setattr(batch, "rows", counted)
    said = trawl.board(book, made, register, tmp_path, judging, (), (), holding=_held)
    assert len(read) == len(lines) and said.startswith("trawl board: 0 winners, 6 refused")
    monkeypatch.setattr(batch, "rows", partial(_raise, OSError("locked")))  # each row its FAULT
    said = trawl.board(book, made, register, tmp_path, judging, (), (), holding=_held)
    assert said.startswith("trawl board: 0 winners, 2 refused, 4 faulted, 0 cells failed;")


def test_the_board_asks_each_rows_proof_once_whatever_its_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = {name: rulebook.specs()[name] for name in ROWS}
    lines, register = UNIVERSE[:3], tmp_path / TRIALS
    made = trawl.plan(book, Preset.QUICK, lines, *WINDOW).cells
    judging, asked, proven = trawl.judging(lambda _l: (), POUND), list[str](), published.proven
    trials.start(register)

    def counted(row: str) -> Any:
        asked.append(row)
        return proven(row)

    monkeypatch.setattr(published, "proven", counted)
    said = trawl.board(book, made, register, tmp_path, judging, (), (), holding=_held)
    assert sorted(asked) == sorted(ROWS) and said.startswith("trawl board: 0 winners, 8 refused")


def test_a_generic_row_of_a_rule_the_first_rung_cannot_judge_names_why(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = {name: rulebook.specs()[name] for name in ROWS}
    lines, register = UNIVERSE[:3], tmp_path / TRIALS
    made = trawl.plan(book, Preset.QUICK, lines, *WINDOW).cells
    monkeypatch.setattr(published, "proven", partial(_raise, ValueError("no judge for it")))
    trials.start(register)
    trawl.board(
        book, made, register, tmp_path, trawl.judging(lambda _l: (), POUND), (), (), holding=_held
    )
    refused = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))["refused"]
    generic = [r["reason"] for r in refused if r["kind"] == "generic"]
    assert generic == ["the first rung cannot judge it: no judge for it"] * len(ROWS)


def test_the_board_holds_each_rows_generic_setting_beside_its_lines(tmp_path: Path) -> None:
    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    lines, register = (line_of("VUSA"), line_of("ISF")), tmp_path / TRIALS
    kept = tmp_path / "quick"
    earns = _walk(7, 0.012)
    window, read = (earns[0].day, earns[-1].day), (lambda _line: earns)
    planned = trawl.plan(book, Preset.QUICK, lines, *window)
    made = planned.cells
    trials.start(register)
    done: tune.Report[Line] = tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)
    trawl.run(planned, Preset.QUICK, register, tmp_path, tmp_path, lambda *_: done)
    for line, cells in made.items():
        sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
        batch.run(cells, read, sweep.journal(kept, line))

    def passes(record: Any) -> Any:  # every setting passes, on both lines
        return _world(record.key.cell.line.symbol, 0.0008, 0, record.key.cell.strategy)

    taken = {f"{line.symbol}.{line.venue}" for line in lines}
    crowned = (passes, _walked, lambda v: v, lambda _lines: (_walked, lambda v: v))
    trawl.board(book, made, register, kept, crowned, (), taken, holding=_held)
    board = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))
    assert [(w["line"], w["kind"]) for w in board["generic"]] == [("ALL", "generic")]
    assert {w["kind"] for w in board["winners"]} == {"ticker-specific"}  # the ladder reads these
    assert sorted(w["line"] for w in board["winners"]) == ["ISF.LSE", "VUSA.LSE"]  # beside it
    lone = {lines[0]: made[lines[0]]}  # one line is never pooled
    assert trawl.board(book, lone, register, kept, crowned, (), taken, holding=_held).startswith(
        "trawl board: 1"
    )
    refused = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))["refused"]
    assert [r["line"] for r in refused if r["kind"] == "generic"] == ["ALL"]
    assert [r["reason"][:11] for r in refused if r["kind"] == "generic"] == ["under 2 lin"]


def test_a_five_minute_rule_never_enters_the_trawls_daily_plan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    book = {name: rulebook.specs()[name] for name in ROWS}
    door = {n: r for n, r in rulebook.daily().items() if n != ROWS[1]}  # one row on other bars
    monkeypatch.setattr(rulebook, "daily", lambda: door)
    made = trawl.plan(book, Preset.QUICK, UNIVERSE[:1], *WINDOW)
    assert list(made.trials) == [f"trawl {ROWS[0]}"]
    assert not any(ROWS[1] in t for ts in made.trials.values() for t in ts)


def test_a_ratio_or_breadth_row_never_enters_the_trawls_plan() -> None:
    book = {
        n: rulebook.specs()[n] for n in (ROWS[0], "mansfield_rs_momentum", "zweig_breadth_thrust")
    }
    made = trawl.plan(book, Preset.QUICK, UNIVERSE[:1], *WINDOW)
    assert not any(
        k.endswith(("mansfield_rs_momentum", "zweig_breadth_thrust")) for k in made.trials
    )
    assert not any(
        "mansfield" in c.strategy or "zweig" in c.strategy for cs in made.cells.values() for c in cs
    )


def test_the_trawl_asks_the_declared_lines_and_his_held_lines_only(tmp_path: Path) -> None:
    declared = SpecRule.declared.universe
    held = [ln for ln in WATCHLIST if ln not in declared][:2]
    other = next(ln for ln in UNIVERSE if ln not in declared and ln not in WATCHLIST)
    for line in (*held, other):  #: the database holds all three
        _keep(tmp_path / "elsewhere", line, path=tmp_path / bars.LIVE)
    assert set(trawl.lines(tmp_path)) == {*declared, *held, other}  # every held line since 12 Dec


def test_the_trawl_takes_every_held_line_a_share_a_pass_and_pools_its_verdict(
    tmp_path: Path,
) -> None:
    held = tuple(UNIVERSE[:5])
    now = datetime(2026, 12, 12, tzinfo=UTC)
    asked: dict[str, str] = {}
    first = trawl.share(held, asked, 2)
    assert first == held[:2], "a line never asked goes first, in the store's order"
    file = tmp_path / "quick.asked.json"
    trawl.remember(file, asked, first, now)
    assert trawl.share(held, trawl.read_asked(file), 2) == held[2:4], "a pass stopped is not lost"
    again = trawl.read_asked(file)
    trawl.remember(file, again, held[2:], now + timedelta(days=1))
    assert trawl.share(held, trawl.read_asked(file), 2) == held[:2], "the oldest asked comes back"


def test_every_stop_a_setting_is_counted_under_is_run(tmp_path: Path) -> None:
    """A line that rises for 400 days and then falls by half: the setting's own exit is a month
    end's, so it holds on; each of his three stops, laid over the same setting, sells the fall
    on its own earlier day; and every trial counted is a cell that ran."""
    rise = [10 * 1.008**i for i in range(400)]
    bars = _bars(rise + [rise[-1] * 0.98**i for i in range(1, 35)])
    book, line = {"faber_tactical": rulebook.specs()["faber_tactical"]}, line_of("VUSA")
    made = trawl.plan(book, Preset.QUICK, [line], bars[0].day, bars[-1].day)
    asked = made.trials["trawl faber_tactical"]
    assert sorted(asked) == sorted(trials.name(c) for c in made.cells[line])
    sold = {}
    for one in made.cells[line][-len(Overlay) :]:  # the setting of the widest average, every stop
        record = cell.run(one, bars)
        sold[one.strategy.partition("|")[2]] = record.trades[0].sold
    own = sold.pop("")
    days = [day for day in sold.values() if day is not None]
    assert len(set(days)) == len(sold) == len(presets.STOP_BLOCKS)  # each its own day
    assert all(bars[399].day < day and (own is None or day < own) for day in days)
    trials.start(tmp_path / "again.jsonl")
    for _ in range(2):  # a second pass counts nothing again
        trawl.run(made, Preset.QUICK, tmp_path / "again.jsonl", tmp_path, tmp_path, _nothing_run)
    assert trials.count(tmp_path / "again.jsonl", "trawl faber_tactical") == len(asked)


def _nothing_run(
    _todo: Sequence[Line], _each: Callable[[Sequence[Line]], None]
) -> tune.Report[Line]:
    return tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)


def test_a_line_with_a_kept_journal_is_judged_whether_or_not_this_pass_took_it(
    tmp_path: Path,
) -> None:
    """A pass takes a share of the lines, but the board judges every line the pass has run: a
    whole journal gets its verdict, a partial one is named for the settings that never ran."""
    book = {name: rulebook.specs()[name] for name in ROWS}
    whole, partial_, none = line_of("VUSA"), line_of("ISF"), line_of("EQQQ")
    earns, register, kept = _walk(7, 0.012), tmp_path / TRIALS, tmp_path / "quick"
    planned = trawl.plan(book, Preset.QUICK, [whole, partial_, none], earns[0].day, earns[-1].day)
    for line, cells in ((whole, planned.cells[whole]), (partial_, planned.cells[partial_][1:])):
        sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
        batch.run(cells, lambda _line: earns, sweep.journal(kept, line))
    held = (whole, partial_, none)
    done = trawl.judged_lines(held, {}, planned.cells, kept)
    assert list(done) == [whole, partial_], "the line with no journal is not on the board"
    trials.start(register)
    trawl.run(planned, Preset.QUICK, register, tmp_path, tmp_path / "ran", _nothing_run)
    judging = trawl.judging(lambda _line: earns, POUND)
    trawl.board(book, done, register, kept, judging, (), (), holding=_held)
    refused = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))["refused"]
    short = {r["line"] for r in refused if "failed or never ran" in r["reason"]}
    assert short == {f"{partial_.symbol}.{partial_.venue}"}, "named for the settings never run"


def test_the_boards_counts_name_why_the_first_rung_cannot_judge() -> None:
    none = "no published rule on file, so no code can be held to it"
    differs = "its code differs from the published rule, at one day"
    rows = (("ISF.LSE", "ema_cross", none), ("VUSA.LSE", "super_trend", none))
    said = trawl.counts(
        [
            trawl_board.Refused(line, row, f"the first rung cannot judge it: {row}: {why}")
            for line, row, why in (*rows, ("ISF.LSE", "cci_trend", differs))
        ],
        0,
    )
    assert "the first rung cannot judge it: no published rule on file 2" in said, said
    assert "cannot judge it: its code differs from the published rule 1" in said, said
    assert "ema_cross" not in said and "super_trend" not in said


def test_the_boards_counts_say_how_many_were_refused_by_each_cause(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = {name: rulebook.specs()[name] for name in ROWS}
    unjudged, kept = ROWS[1], ROWS[0]
    proven = published.proven
    monkeypatch.setattr(
        published,
        "proven",
        lambda row: proven(row) if row != unjudged else _raise(ValueError("no rule on file"), row),
    )
    assert trawl.unjudgeable(book) == {unjudged: "no rule on file"}
    made = trawl.plan(book, Preset.QUICK, UNIVERSE[:2], *WINDOW, trawl.unjudgeable(book))
    assert set(made.trials) == {f"trawl {kept}"}, "its trials are never entered: it never ran"
    assert not any(c.strategy.startswith(unjudged) for c in sum(made.cells.values(), ()))
    register = tmp_path / TRIALS
    trials.start(register)
    judging = trawl.judging(lambda _line: (), POUND)
    said = trawl.board(book, made.cells, register, tmp_path, judging, (), (), holding=_held)
    assert (
        "the first rung cannot judge it: no rule on file 3" in said
    ), f"the counts name no cause: {said}"
    refused = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))["refused"]
    why = "the first rung cannot judge it: no rule on file"
    assert {r["line"] for r in refused if r["reason"] == why and r["row"] == unjudged} == {
        "ALL",
        *(f"{line.symbol}.{line.venue}" for line in UNIVERSE[:2]),
    }, "the board names it on every line and on ALL"


def test_only_a_winner_is_given_its_share_of_shuffled_searches_and_no_answer_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = {r: rulebook.specs()[r] for r in ("kell_breakout", "zweig_breadth_thrust")}
    lines, register, kept = (line_of("VUSA"), line_of("ISF")), tmp_path / TRIALS, tmp_path / "quick"
    earns = _walk(7, 0.012)
    planned = trawl.plan(book, Preset.QUICK, lines, earns[0].day, earns[-1].day)
    made = planned.cells
    trials.start(register)

    def go(_todo: Sequence[Line], _each: Callable[[Sequence[Line]], None]) -> tune.Report[Line]:
        for line, cells in made.items():
            sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
            batch.run(cells, lambda _line: earns, sweep.journal(kept, line))
        return tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)

    trawl.run(planned, Preset.QUICK, register, tmp_path, kept, go)

    def passes(record: Any) -> Any:  # every setting passes, so winners are crowned
        return _world(record.key.cell.line.symbol, 0.0008, 0, record.key.cell.strategy)

    crowned = (passes, _walked, lambda v: v, lambda _lines: (_walked, lambda v: v))
    taken, asked = {"ISF.LSE"}, list[str]()  # VUSA's untaken

    def searched(row: str, _grid: Any, stops: Any) -> Decimal:
        asked.append(f"{row} {sum(map(len, stops.values()))}")
        return Decimal("0.25")

    def on_board(*given: Any) -> dict[str, Any]:
        trawl.board(book, made, register, kept, crowned, (), taken, *given, holding=_held)
        board: dict[str, Any] = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))
        return board

    bare, shuffled = on_board(), on_board(searched)
    assert [w["shuffled"] for w in bare["winners"]] == [""], "none asked: an old board's shape"
    assert [w["shuffled"] for w in shuffled["winners"]] == ["0.25"] and len(asked) == 1
    assert [w["shuffled"] for w in shuffled["generic"]] == [trawl.NOT_ASKED]
    monkeypatch.setattr(trawl, "MOST_CELLS", 1)  # a row over the hour's cells
    wide = on_board(searched)
    assert [w["shuffled"] for w in wide["winners"]] == [trawl.NOT_ASKED] and len(asked) == 1
    assert shuffled["refused"] == bare["refused"] == wide["refused"], "a refused line is not asked"
    for one in (shuffled, wide):  # information only: every other figure is the board's own
        drop = {"shuffled"}
        assert [{k: v for k, v in w.items() if k not in drop} for w in one["winners"]] == [
            {k: v for k, v in w.items() if k not in drop} for w in bare["winners"]
        ]


def test_the_board_judges_each_kept_cell_once_and_pools_its_spread_from_running_totals(
    tmp_path: Path,
) -> None:
    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    earns = _walk(7, 0.012)
    window, read = (earns[0].day, earns[-1].day), (lambda _line: earns)
    world = cache(partial(_world, "VUSA", 0.0008, 0))  #: one book a setting, its line set apart
    lines = tuple(replace(line_of("VUSA"), symbol=f"L{k:03}") for k in range(6))
    planned = trawl.plan(book, presets.Preset.QUICK, lines, *window)
    register, kept = tmp_path / ladder_set_trawl.TRIALS, tmp_path / "quick"
    trials.start(register)
    done: tune.Report[Any] = tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)
    trawl.run(planned, presets.Preset.QUICK, register, tmp_path, tmp_path, lambda *_: done)
    for line, cells in planned.cells.items():
        sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
        batch.run(cells, read, sweep.journal(kept, line))
    judged: list[tuple[str, str]] = []

    def passes(record: Any) -> Any:  # every setting passes, on every line; each judging counted
        judged.append((record.key.cell.strategy, record.key.cell.line.symbol))
        made = world(record.key.cell.strategy)
        return replace(
            made, key=replace(made.key, cell=replace(made.key.cell, line=record.key.cell.line))
        )

    crowned = (passes, _walked, lambda v: v, lambda _lines: (_walked, lambda v: v))
    taken = {f"{line.symbol}.{line.venue}" for line in lines}
    said = trawl.board(book, planned.cells, register, kept, crowned, (), taken, holding=_held)
    kept_cells = sum(len(cells) for cells in planned.cells.values())
    assert said.startswith("trawl board: 6 winners, 1 refused, 0 faulted, 0 cells failed;")
    assert (
        len(judged) == kept_cells == len(set(judged))
    ), f"{len(judged)} first-rung judgements for {kept_cells} kept cells: each once"


def test_the_board_step_says_each_lines_seconds_of_judging_pooling_and_shuffling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    earns = _walk(7, 0.012)
    window, read = (earns[0].day, earns[-1].day), (lambda _line: earns)
    world = cache(partial(_world, "VUSA", 0.0008, 0))
    lines = tuple(replace(line_of("VUSA"), symbol=f"L{k:03}") for k in range(2))
    planned = trawl.plan(book, Preset.QUICK, lines, *window)
    register, kept = tmp_path / TRIALS, tmp_path / "quick"
    trials.start(register)
    done: tune.Report[Any] = tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)
    trawl.run(planned, Preset.QUICK, register, tmp_path, tmp_path, lambda *_: done)
    for line, cells in planned.cells.items():
        sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
        batch.run(cells, read, sweep.journal(kept, line))

    def passes(record: Any) -> Any:
        made = world(record.key.cell.strategy)
        return replace(
            made, key=replace(made.key, cell=replace(made.key.cell, line=record.key.cell.line))
        )

    clock = [0.0]

    def searched(_row: str, _grid: Any, _stops: Any) -> Decimal:
        clock[0] += 100  # the planted slow part: a hundred seconds of shuffling a winner
        return Decimal("0.25")

    crowned = (passes, _walked, lambda v: v, lambda _lines: (_walked, lambda v: v))
    taken = {f"{line.symbol}.{line.venue}" for line in lines}
    capsys.readouterr()
    with monkeypatch.context() as patched:
        patched.setattr("time.monotonic", lambda: clock[0])
        trawl.board(
            book, planned.cells, register, kept, crowned, (), taken, searched, holding=_held
        )
    said = capsys.readouterr().err.splitlines()
    assert said == [
        "trawl board: line 1 of 2, L000.LSE: judged 0s, pooled 0s, shuffled 100s",
        "trawl board: line 2 of 2, L001.LSE: judged 0s, pooled 0s, shuffled 100s",
        "trawl board: pooled rows judged in 0s",
    ]


def test_a_pass_says_on_stderr_when_planning_begins_and_ends_before_any_worker_starts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class Reached(Exception):
        pass

    row = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    seen: list[str] = []
    real = trawl.plan

    def planned(*given: Any) -> Any:
        seen.append(capsys.readouterr().err)
        return real(*given)

    def stopped(*_given: Any) -> Any:
        seen.append(capsys.readouterr().err)
        raise Reached

    monkeypatch.setattr(trawl, "lines", lambda _data: UNIVERSE[:2])
    monkeypatch.setattr(trawl, "daily_rows", lambda _book: row)
    monkeypatch.setattr(trawl, "unjudgeable", lambda _book: {})
    monkeypatch.setattr(tune, "windows", lambda: None)
    monkeypatch.setattr(sweep, "workers", lambda _now: 1)
    monkeypatch.setattr(trawl, "plan", planned)
    monkeypatch.setattr(trawl, "run", stopped)
    (tmp_path / "data").mkdir()
    with pytest.raises(Reached):
        trawl.main(["quick", *(str(tmp_path / n) for n in ("store", "kept", "data"))])
    assert "trawl quick: planning 2 lines\n" in seen[0], "said before the plan is made"
    assert "trawl quick: planned, entering trials\n" in seen[1], "said before the trials"


def test_a_board_stopped_part_way_takes_up_at_the_line_it_reached(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Stopped(BaseException):
        pass

    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    lines, register = (line_of("VUSA"), line_of("ISF")), tmp_path / TRIALS
    kept, earns = tmp_path / "quick", _walk(7, 0.012)
    planned = trawl.plan(book, presets.Preset.QUICK, lines, earns[0].day, earns[-1].day)
    trials.start(register)
    done: tune.Report[Any] = tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)
    trawl.run(planned, presets.Preset.QUICK, register, tmp_path, tmp_path, lambda *_: done)
    for line, cells in planned.cells.items():
        sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
        batch.run(cells, lambda _line: earns, sweep.journal(kept, line))

    def passes(record: Any) -> Any:
        return _world(record.key.cell.line.symbol, 0.0008, 0, record.key.cell.strategy)

    crowned = (passes, _walked, lambda v: v, lambda _lines: (_walked, lambda v: v))
    taken = {f"{line.symbol}.{line.venue}" for line in lines}
    whole = partial(
        trawl.board, book, planned.cells, register, kept, crowned, (), taken, holding=_held
    )
    real, asked, stop_at = trawl.judged, list[Line](), list[Line]()

    def counted(*given: Any) -> Any:
        if given[2] in stop_at:
            raise Stopped
        asked.append(given[2])
        return real(*given)

    monkeypatch.setattr(trawl, "judged", counted)

    def stopped_at_the_second_line(*given: Any) -> None:
        stop_at.append(lines[1])
        with pytest.raises(Stopped):
            whole(*given)
        stop_at.clear()
        asked.clear()

    def judged_again(*given: Any) -> list[Line]:
        asked.clear()
        whole(*given)
        return asked

    whole()
    unbroken = (tmp_path / BOARD).read_text(encoding="utf-8")
    (tmp_path / BOARD).unlink()

    stopped_at_the_second_line()
    assert judged_again() == [lines[1]], "the line judged before the stop was judged again"
    assert json.loads((tmp_path / BOARD).read_text(encoding="utf-8")) == json.loads(unbroken)
    assert judged_again() == [*lines], "a finished board leaves nothing to take up"

    stopped_at_the_second_line()
    journal = sweep.journal(kept, lines[0])
    with journal.open("ab") as out:
        out.write(journal.read_bytes().splitlines(keepends=True)[-1])
    assert judged_again() == [*lines], "a line whose kept cells changed is judged afresh"

    def at(rate: str) -> Callable[[Line], str]:
        return trawl.stamped(lambda _: earns, {earns[0].day: Decimal(rate)})

    stopped_at_the_second_line(None, at("0.8"))
    assert judged_again(None, at("0.7")) == [
        *lines
    ], "a line judged at other rates is judged afresh"

    stopped_at_the_second_line()
    book["faber_tactical"] = replace(book["faber_tactical"], underlying="GOLD")
    assert judged_again() == [*lines], "a line priced by an edited catalogue row is judged afresh"

    stopped_at_the_second_line()
    monkeypatch.setattr(cell, "code_version", lambda *_a, **_k: "other code")
    assert judged_again() == [*lines], "nothing judged by other code is taken up"


def test_a_board_winner_that_does_not_beat_holding_its_line_by_hansens_test_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = {r: rulebook.specs()[r] for r in ("kell_breakout", "zweig_breadth_thrust")}
    lines, register, kept = (line_of("VUSA"), line_of("ISF")), tmp_path / TRIALS, tmp_path / "quick"
    earns = _walk(7, 0.012)
    planned = trawl.plan(book, Preset.QUICK, lines, earns[0].day, earns[-1].day)
    made = planned.cells
    trials.start(register)

    def go(_todo: Sequence[Line], _each: Callable[[Sequence[Line]], None]) -> tune.Report[Line]:
        for line, cells in made.items():
            sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
            batch.run(cells, lambda _line: earns, sweep.journal(kept, line))
        return tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)

    trawl.run(planned, Preset.QUICK, register, tmp_path, kept, go)

    def passes(record: Any) -> Any:
        return _world(record.key.cell.line.symbol, 0.0008, 0, record.key.cell.strategy)

    crowned = (passes, _walked, lambda v: v, lambda _lines: (_walked, lambda v: v))
    asked = list[tuple[int, int]]()

    def on_board(p: str) -> dict[str, Any]:
        def superior(
            family: Sequence[Sequence[float]], holding: Sequence[float], _seed: str
        ) -> Decimal:
            asked.append((len(family), len(holding)))
            return Decimal(p)

        monkeypatch.setattr(shuffled_search, "superior", superior)
        trawl.board(book, made, register, kept, crowned, (), {"ISF.LSE"}, holding=_held)
        board: dict[str, Any] = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))
        return board

    beats = on_board("0.001")
    assert asked and all(f > 0 and h > 0 for f, h in asked), "Hansen is handed gains and holding"
    assert len(beats["winners"]) == 1, "a winner that beats holding stays"
    trails = on_board("0.5")
    assert trails["winners"] == [], "a winner no better than holding is gone"
    new = [r for r in trails["refused"] if r not in beats["refused"]]
    assert len(new) == 1 and "Hansen" in new[0]["reason"], "its line is refused naming the test"
    assert [r for r in trails["refused"] if r in beats["refused"]] == beats["refused"]


def test_the_boards_peak_memory_is_the_same_for_twelve_lines_as_for_eighteen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    #: the holding test keeps nothing from line to line, and traced it takes the test's time
    monkeypatch.setattr(trawl_board, "against_holding", lambda one, *_: one)
    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    earns = _walk(7, 0.012)
    window, read = (earns[0].day, earns[-1].day), (lambda _line: earns)
    world = cache(partial(_world, "VUSA", 0.0008, 0))  #: one book a setting, its line set apart
    kept = tmp_path / "quick"  #: each line's kept runs, made once for both boards
    ran: list[str] = []  #: the first line's journal: every line has its bars, so its cells

    def peak(n: int) -> int:
        root = tmp_path / str(n)
        root.mkdir()
        lines = tuple(replace(line_of("VUSA"), symbol=f"L{k:03}") for k in range(n))
        planned = trawl.plan(book, Preset.QUICK, lines, *window)
        register = root / TRIALS
        trials.start(register)
        done: tune.Report[Any] = tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)
        trawl.run(planned, Preset.QUICK, register, root, root, lambda *_: done)
        for line, cells in planned.cells.items():
            path = sweep.journal(kept, line)
            path.parent.mkdir(parents=True, exist_ok=True)
            if not ran:
                batch.run(cells, read, path)
                ran.append(path.read_text("utf-8"))
            path.write_text(ran[0].replace(lines[0].symbol, line.symbol), "utf-8")

        def passes(record: Any) -> Any:  # every setting passes, on every line
            made = world(record.key.cell.strategy)
            return replace(
                made, key=replace(made.key, cell=replace(made.key.cell, line=record.key.cell.line))
            )

        crowned = (passes, _walked, lambda v: v, lambda _lines: (_walked, lambda v: v))
        taken = {f"{line.symbol}.{line.venue}" for line in lines}
        _ = [world(c.strategy) for cells in planned.cells.values() for c in cells]
        gc.collect()
        tracemalloc.start()
        trawl.board(book, planned.cells, register, kept, crowned, (), taken, holding=_held)
        top = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        return top

    assert peak(18) < peak(12) * 1.1
