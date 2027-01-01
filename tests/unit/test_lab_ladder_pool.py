"""The ladder on the pool (R-RUNNER-110): the rows are the serial run's, in its order; a
worker's break is that cell's row, and the set goes on."""

from __future__ import annotations

import ast
import itertools
import json
import multiprocessing
import os
import threading
import time
from collections.abc import Sequence
from concurrent.futures import Future, ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, call

import pytest
from test_lab_ladder import (  # noqa: F401 - the fixtures are used by name
    AAPL,
    EDGE,
    ISF,
    NOISE,
    VUSA,
    _door,
    _rows,
    eased_off,
    shares_once,
)
from test_lab_ladder import _set as _cells

from desk.lines import Line
from desk.store import Bar
from lab import (
    batch,
    cell,
    folds,
    ladder,
    ladder_kept,
    ladder_parts,
    ladder_pool,
    ladder_set_epon,
    tape,
    trials,
    verdict,
)
from lab.batch import Bars
from lab.ladder_parts import Handed

CLOCK = lambda: datetime(2026, 11, 14, tzinfo=UTC)  # noqa: E731
PLENTY = lambda: (2**36, 2**36)  # noqa: E731  #: free memory read at every ended task


def _plain() -> Bars:
    """`_book` with no edge in either line, for the tests of the pool itself: each cell is judged
    and stops at its first rung, where the edge's hundred shuffles took nine tenths of a pass."""
    return _book(NOISE)


def _book(vusa: Sequence[Bar] = EDGE) -> Bars:
    """What each worker makes for itself: two lines with bars, and one whose bars break."""
    held = _door({VUSA: vusa, ISF: NOISE})

    def bars(line: Line) -> Sequence[Bar]:
        if line == AAPL:
            raise RuntimeError("a bug in the worker")
        return held(line)

    return bars


def _four() -> list[Any]:
    """The four cells both comparisons judge."""
    return [
        *_cells(VUSA, ISF),
        *(c.__class__("bollinger_pullback", c.line, c.start, c.end) for c in _cells(VUSA, ISF)),
    ]


@pytest.fixture(scope="module")
def serial_rows(tmp_path_factory: pytest.TempPathFactory) -> list[Any]:
    """The serial ladder's rows for the four cells, made once for the whole file."""
    home = tmp_path_factory.mktemp("serial")
    ladder.run(home, _book(), {}, _four(), CLOCK)
    return _rows(home)


def test_the_serial_rows_are_judged_once_for_the_whole_file() -> None:
    """The two tests that compare the pool's rows with the serial run's read one shared set:
    the file calls the serial ladder once, from one module-wide fixture."""
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "run"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "ladder"
    ]
    assert len(calls) == 1, f"the serial ladder is run {len(calls)} times in this file"


def test_the_pool_writes_the_serial_runs_rows_in_its_order_and_a_workers_break_is_a_row(
    tmp_path: Path, serial_rows: list[Any]
) -> None:
    todo = _four()
    pooled = tmp_path / "pool"
    said = ladder_pool.run(pooled, _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert _rows(pooled) == serial_rows and "on 2 cores: 4 cells" in said
    again = ladder_pool.run(pooled, _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert "0 judged now, 4 kept from before" in again
    bug = [c.__class__("bollinger_pullback", AAPL, c.start, c.end) for c in _cells(AAPL)]
    broken = ladder_pool.run(
        tmp_path / "broken", _book, {}, [*bug, *_cells(VUSA)], CLOCK, size=2, memory=PLENTY
    )
    bad, fine = _rows(tmp_path / "broken")
    assert bad["error"] == "RuntimeError: a bug in the worker" and "answer" in fine
    assert "1 judged now" in broken and "1 could not be judged" in broken


@pytest.mark.usefixtures("eased_off")  #: its units are the off ladder's, with no placebo rung
def test_a_cells_window_and_fold_years_are_warmed_by_one_task_reading_its_bars_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: E501 - name fixed by the card  # fmt: skip
    """A unit is one cell: its window and its five fold years warmed by one task that reads the
    line once; a pooled plan warms the window alone, as no line runs folds there."""
    (one,) = _cells(VUSA)
    cut = ladder_pool.units([one, *_cells(ISF)])
    assert len(cut) == 2 and [c for c, _ in cut][0] == one
    assert cut[0][1] == tuple(range(2021, 2026)) and len({u for u in cut}) == len(cut)
    assert [y for _, y in ladder_pool.units([one], pooled=True)] == [()]
    door = Mock(side_effect=_book())
    monkeypatch.setitem(ladder_pool._held, "bars", door)
    with tape.on(tmp_path):  #: a spawned worker (Windows) never sees the switch set off above
        ladder_pool._warm(cut[0])
    assert door.mock_calls.count(call(one.line)) == 1, "its line is read once for all six"
    assert 1 <= len(list(tmp_path.glob("*.tape"))) <= 2  # the line, and its market: no tape a fold


def test_a_stop_planted_after_the_first_unit_ends_the_pass_there_and_a_stale_one_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, serial_rows: list[Any]
) -> None:
    todo = _four()
    stop = tmp_path / "pool" / ladder.FOLDER / ladder_pool.STOP
    stop.parent.mkdir(parents=True)
    stop.write_text("main moved")
    os.utime(stop, (1, 1))  # stale: older than the pass's start
    ladder_pool.run(tmp_path / "pool", _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert not stop.exists() and _rows(tmp_path / "pool") == serial_rows
    count, planted = ladder._count, list[int]()
    stop = tmp_path / "cut" / ladder.FOLDER / ladder_pool.STOP
    stop.parent.mkdir(parents=True)

    def plant(*args: Any) -> None:
        if not planted:
            planted.append(stop.write_text("main moved"))
        count(*args)

    monkeypatch.setattr(ladder, "_count", plant)
    with pytest.raises(ladder_pool.Stopped, match="^stopped after a unit: main moved$"):
        ladder_pool.run(tmp_path / "cut", _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert not stop.exists()  #: a typed outcome, never a line of counts read by its words (I5)
    assert _rows(tmp_path / "cut") == serial_rows[:2]


def test_a_run_reads_its_verdicts_once_by_key_and_skips_unchanged_cells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    todo = [*_cells(VUSA, ISF)]
    ladder_pool.run(tmp_path, _plain, {}, todo, CLOCK, size=2, memory=PLENTY)
    results = tmp_path / ladder.FOLDER / f"{ladder.FIRST.stem}.jsonl"
    whole = results.read_bytes()
    results.write_bytes(whole * 3)  #: planted: each cell's verdict superseded twice, as on 4 Dec
    reads, read = list[int](), ladder_kept.Kept._read

    def counted(kept: ladder_kept.Kept) -> None:
        reads.append(1)
        read(kept)

    monkeypatch.setattr(ladder_kept.Kept, "_read", counted)
    again = ladder_pool.run(tmp_path, _plain, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert "0 judged now, 2 kept from before" in again and results.read_bytes() == whole
    reads.clear()
    ladder_pool.run(tmp_path, _plain, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert reads == [1] and results.read_bytes() == whole  #: once by key, nothing re-run


GB = 2**30


def test_a_pass_begun_short_of_memory_takes_more_workers_when_it_returns() -> None:
    """10 Dec EPON: begun while orphans held 36 GB, it kept one worker all morning. The ceiling is
    the cores; `fits` alone sets how many tasks run and workers start, from the first task."""
    assert ladder_pool.workers(cores=8) == 6 and ladder_pool.workers(cores=2) == 1
    readings = iter([15, 15, *[33] * 9])  #: room for one, twice, then for four
    inner = SimpleNamespace(_max_workers=6, held=list[Future[None]]())  #: a pool ended by hand
    inner.submit = lambda *_: inner.held.append(Future()) or inner.held[-1]
    pool = ladder_pool.Yielding(inner, 6, lambda: (64 * GB, next(readings) * GB))  # type: ignore[arg-type]
    [pool.submit(print, n) for n in range(9)]
    for n, (running, most) in enumerate([(1, 1), (1, 1), (4, 4)]):
        assert sum(not f.done() for f in inner.held) == running and inner._max_workers == most
        inner.held[n].set_result(None)
    assert ladder_pool.fits(64 * GB, 40 * GB) == 5 and ladder_pool.fits(64 * GB, 2 * GB) == 1


def test_two_slices_of_one_rule_on_one_worker_build_its_pool_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(ladder_pool._held, "bars", _book())
    monkeypatch.setitem(ladder_pool._held, "pounds", {})
    monkeypatch.setattr(ladder_pool, "_rule_kept", {})
    built: list[Any] = []
    real = ladder.Shared

    def counting(*args: Any) -> Any:
        built.append(real(*args))
        return built[-1]

    monkeypatch.setattr(ladder, "Shared", counting)
    cells = _cells(VUSA)
    task: ladder_pool.Task = (
        cells[:1],
        cells,
        (ladder.FIRST.tag, 1, False),
        [None],
        datetime(2026, 11, 14, tzinfo=UTC),
        tmp_path,
    )
    first, again = ladder_pool._group(task), ladder_pool._group(task)
    assert len(built) == 1, "the second slice of the rule reads the pool the first made"
    assert first[0] == again[0], "its rows equal, byte for byte"


@pytest.mark.parametrize("eased", [True, False])
def test_a_pooled_cell_is_judged_among_its_rules_lines_eased_or_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, eased: bool
) -> None:
    monkeypatch.setattr(verdict, "EASED", eased)
    monkeypatch.setitem(ladder_pool._held, "bars", _book())
    monkeypatch.setitem(ladder_pool._held, "pounds", {})
    cells = _cells(VUSA)
    register = tmp_path / "x.trials.jsonl"
    trials.start(register)
    trials.ask(register, ladder.FIRST.question)
    trials.enter(register, ladder.FIRST.question, [trials.name(c) for c in cells])
    task: ladder_pool.Task = (
        cells,
        cells,
        (ladder.FIRST.tag, 1, False),
        [None],
        datetime(2026, 11, 14, tzinfo=UTC),
        tmp_path,
    )
    ((row,), _) = ladder_pool._group(task)
    assert "error" not in row and "answer" in row
    assert "times 1 trials" in row["rungs"]["luck"][1], "its family, from the folder's registers"

    def _breaks(*_: Any) -> Any:
        raise IndexError("an empty tape")

    monkeypatch.setattr(ladder_pool, "leave", _breaks)
    ((again,), handed) = ladder_pool._group(task)
    assert again == row and not handed.firsts, "a break in handing over leaves rows whole"


def test_the_pool_yields_memory_with_fewer_tasks_at_once_down_to_one_and_grows_back() -> None:
    low = {3, 4, 5, 6}  #: the readings (one per ended task) that find memory short
    reads, allowed = iter(range(99)), list[int]()

    def memory() -> tuple[int, int]:
        return 64 * GB, (5 if next(reads) in low else 64) * GB

    with ThreadPoolExecutor(4) as inner:
        pool = ladder_pool.Yielding(inner, 4, memory)  # type: ignore[arg-type]
        got = []
        for n in range(12):
            got.append(pool.submit(lambda k: k, n).result())
            allowed.append(pool.allowed)
    assert got == list(range(12))  #: every result kept
    assert allowed[0] == 4 and min(allowed) == 1 and allowed[-1] == 4


def test_a_change_re_runs_only_its_own_specs_and_the_set_table_says_rungs_built(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lines, rules = [VUSA, ISF], ["breakout_20_10", "bollinger_pullback"]
    monkeypatch.setattr(ladder_pool, "run", partial(ladder_pool.run, size=2, memory=PLENTY))
    pooled = ladder_set_epon.pooled(_book)
    first = ladder_set_epon.epon(tmp_path, _book(), {}, lines, CLOCK, rules, pooled, records={})
    built, of = ladder.rungs_built()
    table = next((tmp_path / ladder.FOLDER / "sets").glob("*.md")).read_text("utf-8")
    assert f"rungs built: {built} of {of}\n" in table and of == 13
    assert "4 judged now, 0 kept from before" in first
    changed = tape.rule_code
    monkeypatch.setattr(tape, "rule_code", lambda s: "edited" if s == rules[1] else changed(s))
    again = ladder_set_epon.epon(tmp_path, _book(), {}, lines, CLOCK, rules, ladder.run, records={})
    assert "2 judged now, 2 kept from before" in again


def test_a_stale_market_publishes_a_named_gap_never_a_crash(tmp_path: Path) -> None:
    """ISF's bars end before VUSA's last sale: the pre-flight reads the market to the line's
    last bar (one window), so the set refuses to start naming ISF's first missing session;
    a market the keeper never held is named in the set's table (#2293)."""
    stale, rule = _door({VUSA: EDGE, ISF: NOISE[:-400]}), ["breakout_20_10"]
    with pytest.raises(folds.Gaps, match=f"first ISF has no bar on {NOISE[-400].day}"):
        ladder_set_epon.epon(tmp_path, stale, {}, [VUSA], CLOCK, rule, ladder.run)
    ladder_set_epon.epon(tmp_path / "no", _door({VUSA: EDGE}), {}, [VUSA], CLOCK, rule, ladder.run)
    table = next((tmp_path / "no" / ladder.FOLDER / "sets").glob("*.md")).read_text("utf-8")
    assert "ISF's bars end nowhere, none held" in table  #: a market the keeper refuses


def test_the_pool_starts_its_workers_one_way_on_every_machine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    #: O95 I11: Linux forks by default and Windows spawns, so a worker on GitHub inherited what
    #: the PC's never sees (a switch set in the parent); the pool names its one way, spawn
    started: list[str | None] = []

    class Seen(ProcessPoolExecutor):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            way = kwargs.get("mp_context")
            started.append(None if way is None else way.get_start_method())
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(ladder_pool, "ProcessPoolExecutor", Seen)
    said = ladder_pool.run(tmp_path, _plain, {}, _cells(VUSA), CLOCK, size=1, memory=PLENTY)
    assert started == ["spawn"] and "1 judged now" in said


def _planted_book(parked: Path, dies: bool, heals: Path | None = None) -> Bars:
    """What each worker makes for itself, planted: judging `bollinger_pullback` parks the worker
    for good at 0 CPU, or (`dies`) ends its process, until `heals` is written. Each judging of a
    cell is a line of `judged.log` beside `parked`. Only a worker calls this."""
    one = ladder._one

    def planted(c: Any, *args: Any) -> Any:
        with (parked.parent / "judged.log").open("a") as log:
            log.write(c.strategy + "\n")
        if c.strategy != "bollinger_pullback" or (heals and heals.exists()):
            return one(c, *args)
        if dies:
            os._exit(1)
        parked.write_text("x")
        time.sleep(600)  #: the plant: parked here until the pool ends it
        return None

    ladder._one = planted  # type: ignore[assignment]
    return _plain()


def _three_groups() -> list[Any]:
    """A healthy group, the planted one, and a healthy one after it."""
    (vusa,), (isf,) = _cells(VUSA), _cells(ISF)
    return [vusa, vusa.__class__("bollinger_pullback", isf.line, isf.start, isf.end), isf]


FAULT_AT = datetime(2026, 11, 14, 9, tzinfo=UTC)


def _hung(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mends: bool, dies: bool = False
) -> tuple[str, list[Any]]:
    """A run where `bollinger_pullback` hangs (or `dies`) its worker till the first kill (`mends`)
    or for good, the clock leaping once parked: the line told, then rows, judged log, beats."""
    tmp_path.mkdir(exist_ok=True)
    parked, ticks, beats = tmp_path / "parked", itertools.count(1), list[int]()
    healed, kill = tmp_path / "healed", ladder_pool.Yielding.kill

    def killed(pool: ladder_pool.Yielding) -> None:
        beats.append(pool.beats.value)
        kill(pool)
        parked.unlink(missing_ok=True)
        healed.write_text("x") if mends else None

    with monkeypatch.context() as patched:
        patched.setattr(ladder_pool.Yielding, "kill", killed)
        said = ladder_pool.run(
            tmp_path / "run", partial(_planted_book, parked, dies, healed), {}, _three_groups(),
            CLOCK, size=1, memory=PLENTY, faulted_at=lambda: FAULT_AT,
            clock=lambda: next(ticks) * ladder_pool.IDLE if parked.exists() else 0.0,
        )  # fmt: skip
    assert multiprocessing.active_children() == []  #: every worker ended: its memory is freed
    return said, [*_rows(tmp_path / "run"), (tmp_path / "judged.log").read_text().split(), beats]


def test_a_planted_hung_worker_ends_the_set_naming_its_group(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: E501 - name fixed by the plan  # fmt: skip
    """The set ENDS (O342): the hung group is named, its workers ended, a fresh pool judges the
    rest; asked once more, it hangs again: its FAULT says both endings."""
    said, (first, after, hung, _, beats) = _hung(tmp_path, monkeypatch, mends=False)
    assert "answer" in first and "answer" in after  #: kept before, and the set went on
    assert (
        hung["error"].count("no progress for 1800 s") == 2 and hung["tried"] == FAULT_AT.isoformat()
    )
    assert (
        "FAULT: bollinger_pullback on ISF: no progress" in said and "1 could not be judged" in said
    )
    assert len(beats) == 2 and beats[0] > 0  #: a spawned worker's heartbeat reached the parent


def test_a_hung_rule_is_judged_once_more_and_no_other_rule_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: E501 - name fixed by the card  # fmt: skip
    """Red record 11 Dec 23:49: one hung rule faulted 1,965 cells. It goes to the back and is asked
    once more, its first reason kept (above); healed by then, it is judged. No other rule is asked
    again, healed or not. A worker that dies is asked once more too, and named in its FAULT."""
    said, (first, after, dead, *_) = _hung(tmp_path / "dies", monkeypatch, False, dies=True)
    assert "answer" in first and "answer" in after and "BrokenProcessPool" in dead["error"]
    assert (
        "FAULT: bollinger_pullback on ISF: BrokenProcessPool" in said
    )  #: the last, asked once more
    for mends in (False, True):
        said, rows = _hung(tmp_path / str(mends), monkeypatch, mends)
        assert rows[-2].count("bollinger_pullback") == 2 and rows[-2].count("breakout_20_10") == 2
        assert mends == (all("answer" in row for row in rows[:3]) and "FAULT" not in said)


def test_a_planted_raising_end_names_its_group_and_frees_the_slot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: E501 - name fixed by the plan  # fmt: skip
    """`Yielding._end` runs as a callback, so what it raised was swallowed and its slot never freed.
    The first end of each pool breaks, in both asks (the FAULT names the group, both ends in the
    read's words) or the first only (the second ask judges it)."""
    init, armed, breaks = ladder_pool.Yielding.__init__, [0], list[int]()

    def memory() -> tuple[int, int]:
        if armed[0] > 0:
            armed[0] -= 1
            raise RuntimeError("the memory read broke")
        return 2**36, 2**36

    def fresh(pool: ladder_pool.Yielding, *args: Any) -> None:
        armed[0] = 0  #: its own start's read is never the broken one
        init(pool, *args)
        armed[0] = breaks.pop(0)

    monkeypatch.setattr(ladder_pool.Yielding, "__init__", fresh)
    for both in (True, False):
        breaks[:] = [1, 1 if both else 0, 0]
        said = ladder_pool.run(
            tmp_path / str(both), _plain, {}, _three_groups(), CLOCK, size=1, memory=memory
        )
        rows = _rows(tmp_path / str(both))
        broke = [r for r in rows if "error" in r]
        assert [r["cell"][0] for r in broke] == ["breakout_20_10"] * 2 * both  #: the rule awaited
        assert all("answer" in r for r in rows if "error" not in r) and ("FAULT" in said) == both
        for r in broke:  #: the rule asked once more: both ends, in the read's words, in its line
            assert r["error"].count("RuntimeError: the memory read broke") == 2
            assert "FAULT: " + r["error"] in said


def _no_book() -> Bars:
    raise OSError("the store cannot be opened")


def test_workers_that_cannot_start_fail_the_set_loudly_and_write_no_verdict(
    tmp_path: Path,
) -> None:
    with pytest.raises(RuntimeError, match="no ladder worker could start: BrokenProcessPool"):
        ladder_pool.run(tmp_path, _no_book, {}, _three_groups(), CLOCK, size=1, memory=PLENTY)
    assert not _rows(tmp_path)


def test_a_lone_group_is_never_idle_while_its_cells_complete() -> None:
    now, done = [0.0], [0]
    watch = ladder_pool.Watch(lambda: done[0], lambda: now[0])
    for _ in range(10):  #: ten cells, five hours in all, no task of the pool ending
        now[0] += ladder_pool.IDLE - 1
        done[0] += 1
        assert not watch.idle()
    now[0] += ladder_pool.IDLE - 1
    assert not watch.idle()
    now[0] += 1
    assert watch.idle()  #: IDLE with no cell done and no task ended


def test_a_worker_beats_after_each_cell_it_judges_and_each_part_it_warms(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    beats = list[int]()

    class Seen:
        value = property(fget=None, fset=lambda _, stamp: beats.append(stamp))

    monkeypatch.setitem(ladder_pool._held, "beats", Seen())
    monkeypatch.setitem(ladder_pool._held, "bars", _book())
    monkeypatch.setitem(ladder_pool._held, "pounds", {})
    monkeypatch.setattr(ladder, "_one", lambda c, *_: {"cell": c.line.symbol})
    monkeypatch.setattr("lab.cell.run", lambda *_: None)
    cells = [*_cells(VUSA, ISF)]
    ladder_pool._group((cells, cells, (1, 1, False), [None, None], FAULT_AT, Path("unused")))
    assert len(beats) == 2
    ladder_pool._warm((cells[0], (2023,)))  #: its window, then a fold year's two parts
    assert len(beats) == 5


def test_a_group_that_raises_writes_a_fault_row_for_each_of_its_cells(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 8 Dec EPON MemoryError rows: each cell of a group that raises is a FAULT row under its
    key with the error's words, counted in the set's 1% (L20), and tried again next run."""
    monkeypatch.setitem(ladder_pool._held, "bars", _book())
    monkeypatch.setitem(ladder_pool._held, "pounds", {})
    monkeypatch.setattr(ladder, "_one", lambda *_: (_ for _ in ()).throw(MemoryError("out")))
    cells = _cells(VUSA, ISF, AAPL)
    rows, _ = ladder_pool._group(
        (cells, cells, (1, 1, False), [None] * 3, FAULT_AT, Path("unused"))
    )
    assert [row["cell"] for row in rows] == [batch.row(c) for c in cells]
    assert all(row["error"] == "MemoryError: out" and "key" not in row for row in rows)
    said, shown = ladder_parts.faults(rows)
    assert said[0] == "FAULT: 3 of 3 cells at rung worker: MemoryError: out" and not shown


def test_a_worker_holds_no_lines_bars_after_its_group_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pattern 26 (8 Dec EPON, a worker at 19 GB): `cell`'s memo kept every line's bars a worker
    read for its whole pass. After N cells' groups and warm-ups, and after 10N, it holds none;
    bars the door still holds stay memoed, so the memo still answers."""
    monkeypatch.setattr(cell, "_HASHED", {})
    monkeypatch.setitem(ladder_pool._held, "pounds", {})
    monkeypatch.setattr(ladder, "_one", lambda c, bars, *_: {"key": str(cell.key(c, bars(c.line)))})
    monkeypatch.setattr(cell, "run", cell.key)  #: a warm-up hashes its bars as a run does
    monkeypatch.setitem(ladder_pool._held, "bars", lambda _: list(EDGE))  #: a fresh read each time
    (one,) = _cells(VUSA)
    with ThreadPoolExecutor(1) as inner:
        pool = ladder_pool.Yielding(inner, 1, PLENTY)  # type: ignore[arg-type]
        for n in (2, 20):
            group = [replace(one, end=one.end - timedelta(days=k)) for k in range(n)]
            task = (group, group, (1, 1, False), [None] * n, FAULT_AT, Path("unused"))
            assert all("key" in row for row in pool.submit(ladder_pool._group, task).result()[0])
            assert not cell._HASHED, f"after {n} cells' groups a worker holds {len(cell._HASHED)}"
            for c in group:
                pool.submit(ladder_pool._warm, (c, ())).result()
                assert not cell._HASHED, "a warm-up's bars are held after it ends"
        monkeypatch.setitem(ladder_pool._held, "bars", lambda _: EDGE)  #: bars the door holds
        pool.submit(ladder_pool._group, task).result()
    assert len(cell._HASHED) == 20


def test_a_group_of_six_cells_keeps_three_workers_busy_and_writes_the_serial_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rule's cells go to the pool in one slice a worker (a barrier of three holds each slice
    until all three are in): the rows are the serial run's, in its order."""
    (one,) = _cells(VUSA)
    group = [replace(one, end=one.end - timedelta(days=k)) for k in range(6)]
    task: Any = (group, group, (1, 1, False), [None] * 6, FAULT_AT, Path("unused"))
    meet = threading.Barrier(3, timeout=30)
    monkeypatch.setitem(ladder_pool._held, "bars", _book())
    monkeypatch.setitem(ladder_pool._held, "pounds", {})
    monkeypatch.setattr(ladder_pool, "_warm", lambda _: None)
    monkeypatch.setattr(ladder, "_one", lambda c, *_: {"cell": batch.row(c)})
    real = ladder_pool._group
    serial = real(task)[0]
    monkeypatch.setattr(ladder_pool, "_group", lambda t: (meet.wait(), real(t))[1])
    with ThreadPoolExecutor(3) as inner:
        pool = ladder_pool.Yielding(inner, 3, PLENTY)  # type: ignore[arg-type]
        watch = ladder_pool.Watch(pool.progress, lambda: 0.0)
        ((_, rows),) = ladder_pool._read(pool, [task], watch)
    assert rows == serial and pool.most == 3 and pool.ended >= 3


def test_a_rule_with_one_slow_line_leaves_no_worker_idle_while_lines_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One slice held for as long as we like: the other worker still judges every other slice,
    and the rows come back in the group's order once it is let go."""
    (one,) = _cells(VUSA)
    group = [replace(one, end=one.end - timedelta(days=k)) for k in range(8)]
    task: Any = (group, group, (1, 1, False), [None] * 8, FAULT_AT, Path("unused"))
    release, finished, seen = threading.Event(), threading.Event(), []
    monkeypatch.setattr(ladder_pool, "_warm", lambda _: None)

    def judge(part: Any) -> Any:
        if part[0][0] is group[0]:
            assert release.wait(30), "the slow slice was never let go"
        else:
            seen.append(part[0][0])
            finished.set() if len(seen) == len(group) - 1 else None
        return [{"cell": batch.row(c)} for c in part[0]], Handed()

    monkeypatch.setattr(ladder_pool, "_group", judge)
    got: list[Any] = []
    with ThreadPoolExecutor(2) as inner:
        pool = ladder_pool.Yielding(inner, 2, PLENTY)  # type: ignore[arg-type]
        watch = ladder_pool.Watch(pool.progress, lambda: 0.0)
        reader = threading.Thread(target=lambda: got.extend(ladder_pool._read(pool, [task], watch)))
        reader.start()
        every_other = finished.wait(30)
        release.set()
        reader.join(30)
    assert every_other, "a worker sat idle while slices waited behind the slow one"
    assert [r["cell"] for r in got[0][1]] == [batch.row(c) for c in group]


def test_a_pass_under_its_floor_says_slow_and_one_over_it_does_not(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: E501 - name fixed by the card  # fmt: skip
    """The counts line says SLOW, and the cells an hour, once a pass judges under FLOOR of them an
    hour (the heartbeat says the speed too); a pass that judged none, all kept, has no speed. The
    pass's own clock is stepped: no real wait."""
    monkeypatch.setattr(ladder_pool, "IDLE", 1e18)  #: the stepped clock is no idleness

    def run(home: str, step: float) -> str:
        ticks = itertools.count(1)
        return ladder_pool.run(
            tmp_path / home, _plain, {}, _cells(VUSA, ISF), CLOCK, size=1, memory=PLENTY,
            clock=lambda: next(ticks) * step,
        )  # fmt: skip

    slow = run("slow", 10_000.0)
    assert "SLOW" in slow and f"under {ladder_pool.FLOOR:,}" in slow
    assert "SLOW" not in run("fast", 1e-9)
    beat = tmp_path / "slow" / ladder.FOLDER / f"{ladder.FIRST.tag}.heartbeat.json"
    assert json.loads(beat.read_text("utf-8"))["cells_an_hour"] < ladder_pool.FLOOR
    kept = run("slow", 10_000.0)  #: the same cells again
    assert "0 judged now, 2 kept" in kept and "SLOW" not in kept


def test_a_hang_is_named_by_the_rule_in_the_worker_not_the_one_waited_for() -> None:
    (mine,) = _cells(VUSA)
    other = mine.__class__("bollinger_pullback", mine.line, mine.start, mine.end)
    ticks, release = itertools.count(), threading.Event()
    with ThreadPoolExecutor(1) as inner:
        pool = ladder_pool.Yielding(inner, 1, PLENTY)  # type: ignore[arg-type]
        pool.submit(lambda _: release.wait(), (other, None))
        waited = pool.submit(lambda _: None, (mine, None))  #: queued behind the hung one
        watch = ladder_pool.Watch(pool.progress, lambda: next(ticks) * ladder_pool.IDLE)
        with pytest.raises(ladder_pool.Faulted) as fault:
            ladder_pool._await(pool, watch, waited, mine.strategy)
        release.set()
    assert fault.value.rules == {"bollinger_pullback"}


def test_kill_fails_loudly_when_the_pool_has_no_process_table() -> None:
    with ThreadPoolExecutor(1) as inner:
        pool = ladder_pool.Yielding(inner, 1, PLENTY)  # type: ignore[arg-type]
        with pytest.raises(RuntimeError, match="no process table: its workers were not ended"):
            pool.kill()


def _warm_crash_book(once: Path | None) -> Bars:
    """What each worker makes for itself, planted: warming `bollinger_pullback` ends the worker's
    process, every time, or only until `once` is written. Only a worker calls this."""
    warm = ladder_pool._warm

    def planted(unit: ladder_pool.Unit) -> None:
        if unit[0].strategy == "bollinger_pullback" and not (once and once.exists()):
            if once:
                once.write_text("x")
            os._exit(1)
        warm(unit)

    ladder_pool._warm = planted
    return _plain()


def _sizes(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The size of each pool the run builds, in order."""
    sizes = list[int]()

    class Sized(ProcessPoolExecutor):
        def __init__(self, size: int, **kwargs: Any) -> None:
            sizes.append(size)
            super().__init__(size, **kwargs)

    monkeypatch.setattr(ladder_pool, "ProcessPoolExecutor", Sized)
    return sizes


def test_a_worker_dying_in_a_later_rules_warm_up_never_faults_the_group_waited_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A break fails every pending future, so on two workers it names no one: nothing is faulted,
    one worker takes up alone, and its break names exactly its one task. One that does not come
    back (once, then healed) faults nothing at all."""
    sizes, two = _sizes(monkeypatch), _three_groups()[:2]
    said = ladder_pool.run(
        tmp_path, partial(_warm_crash_book, None), {}, two, CLOCK, size=2, memory=PLENTY
    )
    rows = {row["cell"][0]: row for row in _rows(tmp_path)}
    healthy, dead = rows["breakout_20_10"], rows["bollinger_pullback"]
    assert "answer" in healthy, healthy.get("error")
    assert "BrokenProcessPool" in dead["error"]
    assert "FAULT: bollinger_pullback on ISF: " in said and "FAULT: breakout" not in said
    #: narrowed to find it, its normal size, then once more for the dead rule: found again
    assert sizes == [2, 1, 2, 1, 2]
    sizes.clear()
    book, home = partial(_warm_crash_book, tmp_path / "crashed"), tmp_path / "run"
    said = ladder_pool.run(home, book, {}, two, CLOCK, size=2, memory=PLENTY)
    assert all("answer" in row for row in _rows(home)) and "FAULT" not in said
    assert sizes[:2] == [2, 1] and "2 judged now" in said


def _slow_book() -> Bars:
    """What each worker makes for itself, its every cell slept on first: a pass that waits."""
    one = ladder._one

    def slow(*args: Any) -> Any:
        time.sleep(0.5)
        return one(*args)

    ladder._one = slow  # type: ignore[assignment]
    return _plain()


def test_a_running_pass_writes_its_heartbeat_and_where_each_of_its_processes_waits_to_the_ladder_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: E501 - name fixed by the card  # fmt: skip
    """His 10 Dec: EPON's processes run elevated, so no outside tool reads their stacks; each
    writes its own, and the parent says the group in hand. Rows are judged as ever: the pool's
    equal the serial run's with both written (the first test here)."""
    monkeypatch.setattr(ladder_pool, "STACK_SECONDS", 0.05)
    monkeypatch.setattr(ladder_pool, "BEAT_SECONDS", 0.0)
    monkeypatch.setattr(ladder_pool, "LOOK_EVERY", 0.1)
    beats: list[dict[str, Any]] = []
    tell = ladder_pool._tell

    def told(path: Path, text: str) -> None:
        if path.suffix == ".json":
            beats.append(json.loads(text))
        tell(path, text)

    monkeypatch.setattr(ladder_pool, "_tell", told)
    ladder_pool.run(tmp_path, _slow_book, {}, _cells(VUSA, ISF), CLOCK, size=1, memory=PLENTY)
    assert all("answer" in row and "error" not in row for row in _rows(tmp_path))
    folder = tmp_path / ladder.FOLDER
    stacks = {p.stem: p.read_text("utf-8") for p in (folder / ladder_pool.STACKS).glob("*.txt")}
    assert str(os.getpid()) in stacks and len(stacks) == 2  #: the parent's and its worker's
    assert all('File "' in s for s in stacks.values()), stacks
    first = {"rule": "breakout_20_10", "lines": ["ISF", "VUSA"], "done": 0, "planned": 2}
    assert first.items() <= beats[0].items() and beats[0]["at"]
    last = json.loads((folder / f"{ladder.FIRST.tag}.heartbeat.json").read_text("utf-8"))
    assert last == beats[-1] and (last["rule"], last["done"], last["planned"]) == (None, 2, 2)


def test_a_pass_publishing_its_table_keeps_writing_its_heartbeat_naming_its_phase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Red record 11 Dec: EPON judged all its cells, then published beatless for an hour. Publishing
    is three beats long here and the bars are made once, the results read once, for the judge."""
    monkeypatch.setattr(ladder_pool, "BEAT_SECONDS", 0.05)
    beats: list[dict[str, Any]] = []
    tell = ladder_pool._tell

    def told(path: Path, text: str) -> None:
        beats.append(json.loads(text))
        tell(path, text)

    monkeypatch.setattr(ladder_pool, "_tell", told)

    def slow(*_: Any) -> str:
        time.sleep(0.18)
        return "published"

    monkeypatch.setattr(ladder_set_epon, "publish", slow)
    assert (
        ladder_set_epon.epon(tmp_path, _book(), {}, [], rules=[], go=lambda *_: "") == "published"
    )
    assert len(beats) >= 3 and {b["phase"] for b in beats} == {"publishing"}
    made, kept = list[int](), ladder_kept.Kept._read

    def read(k: ladder_kept.Kept) -> None:
        made.append(1)
        kept(k)

    def book() -> Bars:
        made.append(0)
        return _book()

    monkeypatch.setattr(ladder_kept.Kept, "_read", read)
    monkeypatch.setattr(ladder_set_epon, "store", lambda _: ladder_set_epon.Store(book, {}, ()))
    monkeypatch.setattr(ladder_set_epon, "weather_line", lambda *_: "weather")
    monkeypatch.setattr(ladder_set_epon, "epon", lambda *_, **__: "set")
    monkeypatch.setattr(ladder_set_epon, "collector", SimpleNamespace(macro=lambda *_: {}))
    assert ladder_set_epon.judge(tmp_path) == "set" + chr(10) + "weather" and made == [0, 1]
