"""The ladder on the pool (R-RUNNER-110): the rows are the serial run's, in its order; a
worker's break is that cell's row, and the set goes on."""

from __future__ import annotations

import multiprocessing
import os
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from test_lab_ladder import (  # noqa: F401 - eased_off is used by name
    AAPL,
    EDGE,
    ISF,
    NOISE,
    VUSA,
    _door,
    _rows,
    eased_off,
)
from test_lab_ladder import _set as _cells

from desk.lines import Line
from desk.store import Bar
from lab import (
    folds,
    ladder,
    ladder_kept,
    ladder_pool,
    ladder_set_epon,
    ladder_set_first,
    tape,
    trials,
    verdict,
)
from lab.batch import Bars

CLOCK = lambda: datetime(2026, 11, 14, tzinfo=UTC)  # noqa: E731
PLENTY = lambda: (2**36, 2**36)  # noqa: E731  #: free memory read at every ended task


def _book() -> Bars:
    """What each worker makes for itself: two lines with bars, and one whose bars break."""
    held = _door({VUSA: EDGE, ISF: NOISE})

    def bars(line: Line) -> Sequence[Bar]:
        if line == AAPL:
            raise RuntimeError("a bug in the worker")
        return held(line)

    return bars


def test_the_pool_writes_the_serial_runs_rows_in_its_order_and_a_workers_break_is_a_row(
    tmp_path: Path,
) -> None:
    todo = [
        *_cells(VUSA, ISF),
        *(c.__class__("trend_50_200", c.line, c.start, c.end) for c in _cells(VUSA, ISF)),
    ]
    serial, pooled = tmp_path / "serial", tmp_path / "pool"
    ladder.run(serial, _book(), {}, todo, CLOCK)
    said = ladder_pool.run(pooled, _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert _rows(pooled) == _rows(serial) and "on 2 cores: 4 cells" in said
    again = ladder_pool.run(pooled, _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert "0 judged now, 4 kept from before" in again
    bug = [c.__class__("trend_50_200", AAPL, c.start, c.end) for c in _cells(AAPL)]
    broken = ladder_pool.run(
        tmp_path / "broken", _book, {}, [*bug, *_cells(VUSA)], CLOCK, size=2, memory=PLENTY
    )
    bad, fine = _rows(tmp_path / "broken")
    assert bad["error"] == "RuntimeError: a bug in the worker" and "answer" in fine
    assert "1 judged now" in broken and "1 could not be judged" in broken


@pytest.mark.usefixtures("eased_off")  #: its units are the off ladder's, with no placebo rung
def test_a_unit_is_one_lines_one_fold_so_one_lines_history_spreads_over_the_workers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (one,) = _cells(VUSA)
    cut = ladder_pool.units([one, *_cells(ISF)])
    assert len(cut) == 2 * (1 + folds.YEARS) and len({u for u in cut}) == len(cut)
    assert [y for c, y in cut if c == one] == [None, *range(2021, 2026)]  # five folds, one cell
    monkeypatch.setitem(ladder_pool._held, "bars", _book())  #: warmed here, as a worker would:
    with tape.on(tmp_path):  #: a spawned worker (Windows) never sees the switch set off above
        for unit in (u for u in cut if u[0] == one):
            ladder_pool._warm(unit)
    warmed = len(list(tmp_path.glob("*.tape")))
    assert 1 <= warmed <= 2  # the line, and its market where reached: never a tape per fold


def test_a_stop_planted_after_the_first_unit_ends_the_pass_there_and_a_stale_one_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    todo = [
        *_cells(VUSA, ISF),
        *(c.__class__("trend_50_200", c.line, c.start, c.end) for c in _cells(VUSA, ISF)),
    ]
    serial = tmp_path / "serial"
    ladder.run(serial, _book(), {}, todo, CLOCK)
    stop = tmp_path / "pool" / ladder.FOLDER / ladder_pool.STOP
    stop.parent.mkdir(parents=True)
    stop.write_text("main moved")
    os.utime(stop, (1, 1))  # stale: older than the pass's start
    ladder_pool.run(tmp_path / "pool", _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert not stop.exists() and _rows(tmp_path / "pool") == _rows(serial)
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
    assert _rows(tmp_path / "cut") == _rows(serial)[:2]


def test_a_run_reads_its_verdicts_once_by_key_and_skips_unchanged_cells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    todo = [*_cells(VUSA, ISF)]
    ladder_pool.run(tmp_path, _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    results = tmp_path / ladder.FOLDER / f"{ladder.FIRST.stem}.jsonl"
    whole = results.read_bytes()
    results.write_bytes(whole * 3)  #: planted: each cell's verdict superseded twice, as on 4 Dec
    reads, read = list[int](), ladder_kept.Kept._read

    def counted(kept: ladder_kept.Kept) -> None:
        reads.append(1)
        read(kept)

    monkeypatch.setattr(ladder_kept.Kept, "_read", counted)
    again = ladder_pool.run(tmp_path, _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert "0 judged now, 2 kept from before" in again and results.read_bytes() == whole
    reads.clear()
    ladder_pool.run(tmp_path, _book, {}, todo, CLOCK, size=2, memory=PLENTY)
    assert reads == [1] and results.read_bytes() == whole  #: once by key, nothing re-run


GB = 2**30


def test_the_pool_is_sized_by_free_memory_beyond_a_reserve_of_a_fifth_and_never_below_one() -> None:
    assert ladder_pool.workers(64 * GB, 40 * GB, cores=8) == 5  #: (40 - 12.8) / 5, floored
    assert ladder_pool.workers(64 * GB, 60 * GB, cores=8) == 6  #: the cores' bound: 8 - 2
    assert ladder_pool.workers(64 * GB, 15 * GB, cores=8) == 1  #: only 2.2 GB beyond the reserve
    assert ladder_pool.workers(64 * GB, 2 * GB, cores=8) == 1  #: below the reserve: one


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
        (ladder.FIRST.tag, 1),
        [None],
        datetime(2026, 11, 14, tzinfo=UTC),
        tmp_path,
    )
    (row,) = ladder_pool._group(task)
    assert "error" not in row and "answer" in row
    assert "times 1 trials" in row["rungs"]["luck"][1], "its family, from the folder's registers"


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
    lines, rules = [VUSA, ISF], ["breakout_20_10", "trend_50_200"]
    monkeypatch.setattr(ladder_pool, "run", partial(ladder_pool.run, size=2, memory=PLENTY))
    pooled = ladder_set_epon.pooled(_book)
    first = ladder_set_epon.epon(tmp_path, _book(), {}, lines, CLOCK, rules, pooled, records={})
    built, of = ladder.rungs_built()
    table = next((tmp_path / ladder.FOLDER / "sets").glob("*.md")).read_text("utf-8")
    assert f"rungs built: {built} of {of}\n" in table and of == 15
    assert "4 judged now, 0 kept from before" in first
    changed = tape.rule_code
    monkeypatch.setattr(tape, "rule_code", lambda s: "edited" if s == rules[1] else changed(s))
    again = ladder_set_epon.epon(tmp_path, _book(), {}, lines, CLOCK, rules, ladder.run, records={})
    assert "2 judged now, 2 kept from before" in again
    one = ladder_set_first.first(tmp_path / "one", _book, {}, _cells(VUSA, ISF), CLOCK)
    table = (tmp_path / "one" / ladder.FOLDER / "sets" / "1.md").read_text("utf-8")
    assert f"rungs built: {built} of {of}\n" in table and "2 judged now" in one  #: set 1 too
    assert "survivorship: 2 of 2 lines not corrected" in one and "SET 1: 1 rules" in one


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
    said = ladder_pool.run(tmp_path, _book, {}, _cells(VUSA), CLOCK, size=1, memory=PLENTY)
    assert started == ["spawn"] and "1 judged now" in said


def _hung_book(marker: Path) -> Bars:
    """What each worker makes for itself: once the marker is planted, ISF's bars never come
    (a worker parked at 0 CPU); until then they do."""
    held = _door({VUSA: EDGE, ISF: NOISE})

    def bars(line: Line) -> Sequence[Bar]:
        if line == ISF and marker.exists():
            time.sleep(600)  #: the plant: parked here until the pool ends it
        return held(line)

    return bars


def _two_rules() -> list[Any]:
    """Rule one on VUSA (judged at once), rule two on ISF (the hung group)."""
    (vusa,), (isf,) = _cells(VUSA), _cells(ISF)
    return [vusa, vusa.__class__("trend_50_200", isf.line, isf.start, isf.end)]


def test_a_planted_hung_worker_ends_the_set_naming_its_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hypothesis (#3380, O342): a worker that never answers leaves `_read` waiting for its
    future for ever, the slot and its 4.3 GB held. Idle is no task ended for `patience`."""
    marker, count = tmp_path / "parked", ladder._count
    monkeypatch.setattr(ladder, "_count", lambda *a: (marker.write_text("x"), count(*a))[1])
    with pytest.raises(ladder_pool.Faulted, match=r"trend_50_200 on ISF: no task ended"):
        ladder_pool.run(
            tmp_path / "run",
            partial(_hung_book, marker),
            {},
            _two_rules(),
            CLOCK,
            size=2,
            memory=PLENTY,
            patience=20,
        )
    vusa, isf = _rows(tmp_path / "run")  #: the group judged before the end is kept by its key
    assert "answer" in vusa and "no task ended" in isf["error"] and isf["cell"][1] == "ISF"
    assert multiprocessing.active_children() == []  #: every worker ended: its memory is freed


def test_a_planted_raising_end_names_its_group_and_frees_the_slot(tmp_path: Path) -> None:
    """`Yielding._end` runs as a future callback, so what it raised was swallowed and its slot
    never freed: a pool of one waited on a queue nothing dispatched."""
    reads = iter(range(99))

    def memory() -> tuple[int, int]:
        if next(reads) >= 1:
            raise RuntimeError("the memory read broke")
        return 2**36, 2**36

    with pytest.raises(ladder_pool.Faulted, match="the memory read broke"):
        ladder_pool.run(
            tmp_path, _book, {}, _two_rules(), CLOCK, size=1, memory=memory, patience=60
        )
    assert multiprocessing.active_children() == []


def test_a_busy_slow_worker_is_not_idle_while_the_pool_ends_tasks() -> None:
    with ThreadPoolExecutor(2) as inner:
        pool = ladder_pool.Yielding(inner, 2, PLENTY)  # type: ignore[arg-type]
        slow = pool.submit(time.sleep, 2.5)  #: past `patience`, but others end meanwhile
        for _ in range(8):
            pool.submit(time.sleep, 0.3).result()
        ladder_pool._await(pool, slow, "group", 1.0)  #: ended by now: no fault
        parked = pool.submit(time.sleep, 3)  #: nothing else ends: idle
        with pytest.raises(ladder_pool.Faulted, match="no task ended for 1"):
            ladder_pool._await(pool, parked, "group", 1.0)
