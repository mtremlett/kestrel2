"""ladder_pool - THE LADDER ON ALL THE PC'S CORES (R-RUNNER-110): `lab/ladder.py`'s cells judged
in workers at below-normal priority, as many as the cores and the FREE MEMORY allow
(R-RUNNER-203). The rows are the serial run's, in its order, written by the parent alone; a
worker reads the bars itself and keeps its simulations as tapes (`lab/tape.py`). A GROUP is a
run of consecutive cells of one rule, cut to four slices a worker (`_slices`), all judging it
at once. A cell whose judging breaks in a worker is that cell's FAULT row, never the set's end.

THE UNIT OF WORK (R-RUNNER-166) is a rule's line, its window and folds: warmed, one task, kept as
tapes, so a group reads tapes instead of simulating. The warm runs `AHEAD` rules before it.

A RUNNING PASS SAYS WHERE IT IS (his 10 Dec): every process dumps its stack to
`stacks/<pid>.txt`, and the parent writes the group in hand to `<tag>.heartbeat.json`.
"""

from __future__ import annotations

import json
import math
import multiprocessing
import os
import sys
import threading
import time
import traceback
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import BrokenExecutor, Future, ProcessPoolExecutor, wait
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from datetime import UTC, date, datetime
from functools import partial
from itertools import groupby
from pathlib import Path
from types import SimpleNamespace
from typing import Any, BinaryIO

from lab import batch, cell, ladder, ladder_kept, tape, tune, verdict
from lab.batch import Bars
from lab.cell import Cell
from lab.folds import YEARS
from lab.ladder import FIRST, Plan
from lab.ladder_parts import HANDED, Handed, leave
from lab.rung import Answer, Rates

SPARE = 2  #: cores left to the rest of the PC
#: How every machine starts a worker (O95 I11): Linux would fork, handing the worker whatever
#: the parent had set, which Windows never does; one way, so GitHub's run is the PC's
START = "spawn"
RESERVE = 0.2  #: the share of the PC's memory kept free of the pool
PEAK = 5 * 2**30  #: bytes one worker reaches at its peak, as measured overnight
BELOW_NORMAL = 0x4000  #: Windows' BELOW_NORMAL_PRIORITY_CLASS
Task = tuple[
    list[Cell],
    list[Cell],
    tuple[int | str, int, bool],
    list[verdict.Row | None],
    datetime,
    Path,
]
SLICES_A_WORKER = 4  #: a rule's group is cut to this many slices a worker
FAULT_NAMES_LINES = 3  #: lines a told FAULT names; a longer group is its count and these
AHEAD = 2  #: rules warmed before the one whose group is being read
Unit = tuple[Cell, tuple[int, ...]]  #: a line's cell and the fold years warmed beside its window
Held = tuple[Callable[[], Bars], Rates, Path]  #: bars, rates and the ladder's folder
_held: dict[str, Any] = {}  #: a worker's bars and rates, set once as it starts
_kept = ExitStack()  #: holds the worker's tape context open


STOP = "STOP"  #: the file the runner writes in the ladder's folder to ask a pass to end
STOPPED = "stopped after a unit"  #: how a pass cut short by STOP begins its answer
IDLE = 1800.0  #: seconds with no cell done and no task ended before a worker is idle (O342)
LOOK_EVERY = 1.0  #: how often a waiting parent looks at the workers' progress
BROKE = "worker"  #: the rung a cell FAULTs at when its worker broke judging it
STACKS = "stacks"  #: the folder in the ladder's where each process of a pass dumps its stack
STACK_SECONDS = 600.0  #: how often each process of a pass dumps where it waits
BEAT_SECONDS = 120.0  #: how often the parent writes the pass's heartbeat
FLOOR = 59_000  #: cells an hour under which a pass says SLOW (39,674 measured beside a pass)


class Stopped(Exception):
    """A pass cut short by STOP, why in its one argument: typed (O95 I5), never read from words."""

    def __str__(self) -> str:
        return f"{STOPPED}: {self.args[0]}"


class Faulted(RuntimeError):
    """Workers idle or a pool broken (O342): why, and the rules they held; it never leaves `run`."""

    def __init__(self, why: str, rules: frozenset[str]) -> None:
        super().__init__(why)
        self.rules = rules


class Broke(Faulted):
    """The pool itself broke: with more than one worker its `rules` are only suspects."""


class Heart:
    """The pass's heartbeat, at most every BEAT_SECONDS: `<tag>.heartbeat.json` with the moment, the
    group in hand, cells done of planned, tasks ended and seconds since a worker last beat."""

    def __init__(
        self, path: Path, left: list[Task], wall: Callable[[], datetime], tally: Counter[str]
    ) -> None:
        self.path, self.left, self.wall, self.tally = path, left, wall, tally
        self.planned, self.last = sum(len(t[0]) for t in left), -math.inf
        self.began: float | None = None  #: the clock at the first look

    def __call__(self, seen: tuple[int, int], now: float) -> None:
        """Write, unless written under BEAT_SECONDS ago; always once every group is done."""
        if self.left and now - self.last < BEAT_SECONDS:
            return
        self.last, (ended, beat) = now, seen
        self.began = now if self.began is None else self.began
        group = self.left[0][0] if self.left else []
        said = {
            "at": self.wall().isoformat(),
            "rule": group[0].strategy if group else None,
            "lines": sorted({c.line.symbol for c in group}),
            "done": self.planned - sum(len(t[0]) for t in self.left),
            "planned": self.planned,
            "cells_an_hour": self.speed(now),
            "tasks_ended": ended,
            "worker_beat_seconds_ago": (time.monotonic_ns() - beat) / 1e9 if beat else None,
        }
        _tell(self.path, json.dumps(said))

    def speed(self, now: float) -> int | None:
        """Cells this pass judged an hour since its first look (one kept is no speed), or None."""
        done = self.tally["judged"]
        if self.began is None or done == 0 or now <= self.began:
            return None
        return round(done * 3600 / (now - self.began))


def _tell(path: Path, text: str) -> None:
    """`text` over what `path` held, in place (never swapped: pattern 19). A write refused is told
    on stderr, never the pass's end: the file only says where the pass is."""
    try:
        path.touch()
        with path.open("r+", encoding="utf-8") as out:
            out.write(text)
            out.truncate()
    except OSError as error:
        sys.stderr.write(f"ladder: {path} not written: {error}\n")


@contextmanager
def beating(path: Path, phase: str) -> Iterator[None]:
    """`path` beaten at once and every BEAT_SECONDS, naming the `phase` (publishing, weather)."""
    over = threading.Event()

    def beat() -> None:
        while True:
            _tell(path, json.dumps({"at": datetime.now(UTC).isoformat(), "phase": phase}))
            if over.wait(BEAT_SECONDS):
                return

    thread = threading.Thread(target=beat, name=f"beat-{phase}", daemon=True)
    thread.start()
    try:
        yield
    finally:
        over.set()
        thread.join()


def _quiet(seen: object, now: float) -> None:
    """No heartbeat: a watch with no pass's file to write."""


class Watch:
    """Idle is NO PROGRESS: what `progress` reads has not changed for IDLE seconds. Each look
    is offered to `heart`."""

    def __init__(
        self,
        progress: Callable[[], object],
        clock: Callable[[], float],
        heart: Callable[[Any, float], None] = _quiet,
    ) -> None:
        self.progress, self.clock, self.heart = progress, clock, heart
        self.seen, self.since = progress(), clock()
        heart(self.seen, self.since)

    def beat(self) -> None:
        """Offer the heart a look between waits: a pass whose groups end fast still beats."""
        self.heart(self.progress(), self.clock())

    def idle(self) -> bool:
        """Look once: any change starts the count again."""
        seen = self.progress()
        self.heart(seen, self.clock())
        if seen != self.seen:
            self.seen, self.since = seen, self.clock()
            return False
        return self.clock() - self.since >= IDLE


def _asked(stop: Path, began: float) -> str | None:
    """Why the runner asked this pass to stop, or None. A STOP older than the pass's start is
    removed and ignored; one written after it is read and left for the pass to remove."""
    if not stop.exists():
        return None
    if stop.stat().st_mtime < began:
        stop.unlink()
        return None
    return stop.read_text(encoding="utf-8").strip() or "asked to stop"


def workers(cores: int | None = None) -> int:
    """The pool's ceiling: every core but SPARE, at least one. Never the memory at a pass's start
    (10 Dec EPON kept one worker all morning): `Yielding` reads that at every task."""
    return max(1, (cores or os.cpu_count() or 1) - SPARE)


def fits(total: int, free: int) -> int:
    """How many workers the free memory beyond a reserve of RESERVE of the PC's (for the desk,
    the Gateway and lane sessions) holds, at PEAK each; at least one."""
    return max(1, int((free - RESERVE * total) // PEAK))


def _memory() -> tuple[int, int]:
    """This PC's memory, in bytes: in all, and free."""
    machine = tune.windows()
    try:
        return machine.memory()
    finally:
        machine.close()


class Yielding:
    """The pool that YIELDS MEMORY (R-RUNNER-273): at most `size` tasks run at once, the free
    memory read as it starts and again as each task ends, the number allowed set to what it
    holds (down to one, up to `size` once it returns); a worker starts only when one is allowed.
    Queued tasks keep their order; every finished task keeps its result. The workers themselves
    stay up; the work given them is what shrinks."""

    def __init__(
        self,
        pool: ProcessPoolExecutor,
        size: int,
        memory: Callable[[], tuple[int, int]],
        beats: Any = None,  #: the workers' shared heartbeat, a ctypes value
    ) -> None:
        self.pool, self.size, self.memory = pool, size, memory
        self.beats = SimpleNamespace(value=0) if beats is None else beats
        self.allowed, self.running, self.ended, self.most = min(size, fits(*memory())), 0, 0, 0
        self.busy: dict[Future[Any], Any] = {}  #: what the workers hold now, by its future
        self.lost: list[Any] = []  #: what they held when the pool broke
        self.queue: list[tuple[Callable[[Any], Any], Any, Future[Any]]] = []
        self.lock = threading.Lock()
        #: the pool starts a worker for a task sent from `_end` before it counts the one that
        #: ended as idle, so it may start no more than were ever allowed (3.11: no public way)
        self.cap = vars(pool)
        if "_max_workers" not in self.cap:
            raise RuntimeError("the pool has no worker count: it would start one per task")

    def submit(self, fn: Callable[[Any], Any], arg: Any) -> Future[Any]:
        """Queue one task; its future is set when it ends."""
        mine: Future[Any] = Future()
        with self.lock:
            self.queue.append((fn, arg, mine))
        self._dispatch()
        return mine

    def _dispatch(self) -> None:
        with self.lock:
            self.most = self.cap["_max_workers"] = max(self.most, self.allowed)
            sent = []
            while self.queue and self.running < self.allowed:
                sent.append(self.queue.pop(0))
                self.busy[sent[-1][2]] = sent[-1][1]
                self.running += 1
        for fn, arg, mine in sent:
            try:
                done = self.pool.submit(partial(_forgetting, fn), arg)  #: no bars kept after
                done.add_done_callback(partial(self._end, mine=mine))
            except BaseException as error:  # noqa: BLE001 - handed on to the waiting future
                with self.lock:  #: it never reached a worker
                    self.running -= 1
                    self.busy.pop(mine, None)
                mine.set_exception(error)
                self._fail_queued(error)  #: a pool that takes no task would never end one

    def _fail_queued(self, error: BaseException) -> None:
        """Tell every queued task why it will never run, so none is left waiting."""
        with self.lock:
            waiting, self.queue = self.queue, []
        for _, _, queued in waiting:
            queued.set_exception(error)

    def _end(self, done: Future[Any], mine: Future[Any]) -> None:
        """One task ended: free its slot, count it as progress, pass its result on, re-read
        the memory and set the number allowed. A callback's own raise is swallowed by the
        future, so nothing here may leave the slot held or a queued task waiting (O342)."""
        with self.lock:
            self.running -= 1
            self.ended += 1
            arg = self.busy.pop(mine, None)
            if not done.cancelled() and isinstance(done.exception(), BrokenExecutor):
                self.lost.append(arg)
        if done.cancelled():
            mine.cancel()
        elif done.exception() is not None:
            mine.set_exception(done.exception())
        else:
            mine.set_result(done.result())
        try:
            total, free = self.memory()
        except Exception as error:  # noqa: BLE001 - told to every queued task, never swallowed
            self._fail_queued(error)
            return
        with self.lock:
            self.allowed = min(self.size, fits(total, free))
        self._dispatch()

    def progress(self) -> tuple[int, int]:
        """Tasks ended and the workers' last heartbeat: either changing is progress."""
        return self.ended, self.beats.value

    def held(self) -> list[Any]:
        """The arguments of the tasks in the workers now, and of those lost to a break."""
        with self.lock:
            return [*self.lost, *self.busy.values()]

    def kill(self) -> None:
        """End every worker process at once, freeing its memory, and drop what is queued."""
        table = getattr(self.pool, "_processes", None)  # 3.11 has no public way to end them
        if table is None:
            raise RuntimeError("the pool has no process table: its workers were not ended")
        held = list(table.values())
        self.shutdown(wait=False, cancel_futures=True)
        for proc in held:
            proc.kill()
            proc.join()

    def shutdown(self, wait: bool = True, cancel_futures: bool = False) -> None:
        """The pool's shutdown; tasks still queued here are dropped when asked to cancel."""
        if cancel_futures:
            with self.lock:
                self.queue.clear()
        self.pool.shutdown(wait=wait, cancel_futures=cancel_futures)


def _beat() -> None:
    """A worker's heartbeat: the time of its last step, which the parent only compares. No lock,
    so a worker ended mid-write holds nothing. None is kept when a group is judged in-process."""
    if "beats" in _held:
        _held["beats"].value = time.monotonic_ns()


@contextmanager
def _stacks(folder: Path, every: float) -> Iterator[None]:
    """While open, every `every` seconds this process's threads' stacks, the latest only, in
    `<folder>/stacks/<pid>.txt`: a stalled pass read without attaching to it. A thread of its own
    holding the lock (`faulthandler`'s watchdog reads a running thread's frames without it, and a
    busy worker died mid-dump: docs/lanes/rungs.md)."""
    (folder / STACKS).mkdir(parents=True, exist_ok=True)
    path, ended = folder / STACKS / f"{os.getpid()}.txt", threading.Event()

    def dump() -> None:
        while not ended.wait(every):
            said = [datetime.now(UTC).isoformat()]
            for n, frame in sys._current_frames().items():
                said += [f"Thread {n}:", "".join(traceback.format_stack(frame))]
            _tell(path, "\n".join(said))

    thread = threading.Thread(target=dump, name="stacks", daemon=True)
    thread.start()
    try:
        yield
    finally:
        ended.set()
        thread.join()


def _begin(
    make_bars: Callable[[], Bars],
    pounds: Rates,
    folder: Path,
    beats: Any,  #: the shared heartbeat, a ctypes value
    every: float,
) -> None:
    """A worker's start: below normal priority, its own bars, its simulations kept as tapes in
    the ladder's `folder`, its stack dumped there every `every` seconds (the parent's number)."""
    if sys.platform == "win32":
        import ctypes

        kernel = ctypes.windll.kernel32
        kernel.SetPriorityClass(kernel.GetCurrentProcess(), BELOW_NORMAL)
    else:
        os.nice(10)
    _held.update(bars=make_bars(), pounds=pounds, beats=beats)
    _beat()  #: started: a pool that never beat could not start at all
    _kept.enter_context(tape.on(folder / tape.FOLDER))  #: for the worker's whole life
    _kept.enter_context(_stacks(folder, every))


#: The worker's last rule: its key (cells, registers folder) and its `Shared`
_rule_kept: dict[str, Any] = {}


def units(cells: Sequence[Cell], pooled: bool = False) -> list[Unit]:
    """A unit per cell: its whole window and, unless the plan is pooled (no line runs folds
    there), the fold years `lab/folds.py`'s `pool` takes: the last YEARS whole years."""
    out: list[Unit] = []
    for c in cells:
        last = c.end.year if c.end >= date(c.end.year, 12, 31) else c.end.year - 1
        out.append((c, () if pooled else tuple(range(last - YEARS + 1, last + 1))))
    return out


def _parts(made: Cell, own: Sequence[Any], year: int | None) -> list[Cell]:
    """The cells a unit simulates, as `folds._stretch` cuts them: a year's in-sample (all before
    it) and out-of-sample (the year), each if the line has a bar in it."""
    if year is None:
        return [made]
    spans = ((None, date(year - 1, 12, 31)), (date(year, 1, 1), date(year, 12, 31)))
    parts = []
    for first, end in spans:
        begin = made.start if first is None else max(first, made.start)
        if begin <= end and any(begin <= bar.day <= end for bar in own):
            parts.append(Cell(made.strategy, made.line, begin, end))
    return parts


def _warm(unit: Unit) -> None:
    """One unit's simulations, kept as tapes by `_begin`'s context: its window's, then each fold
    year's, the line read once. A break is not told here: the group meets it again in its own
    cell and says it as that cell's row."""
    c, years = unit
    try:
        made, own, _ = ladder._resolve(c, _held["bars"])
        for year in (None, *years):
            for part in _parts(made, own, year):
                cell.run(part, own)
                _beat()
    except Exception:  # noqa: BLE001 - the cell's group meets it and records it as its row
        return


def _shared(rule_cells: Sequence[Cell], registers: Path) -> ladder.Shared:
    """The rule's `Shared`, its pool built once however many slices of it this worker is asked:
    the last rule's is kept and dropped at the next rule's. Its `handed` is each slice's own."""
    key = (tuple(rule_cells), registers)
    if _rule_kept.get("key") != key:
        _rule_kept.update(key=key, shared=ladder.Shared(rule_cells, registers))
    shared: ladder.Shared = _rule_kept["shared"]
    return replace(shared, handed=Handed())


def _group(task: Task) -> tuple[list[verdict.Row], Handed]:
    """One group's rows, each cell's as `ladder._one` makes it, and what its cells leave the
    baskets (`ladder_parts.leave`): their first rungs and stress books, made here, in the worker."""
    group, rule_cells, tagged, was, now, registers = task
    shared = _shared(rule_cells, registers)
    rows: list[verdict.Row] = []
    for c, before in zip(group, was, strict=True):
        try:
            held, pool = _held["bars"], shared.pools.get(c.strategy)
            rows.append(ladder._one(c, held, _held["pounds"], tagged, before, shared, now, pool))
        except Exception as error:  # noqa: BLE001 - a cell's break is its row, not the set's end
            rows.append(_broke(c, tagged, now, f"{type(error).__name__}: {error}"))
        _beat()
    #: a cell that broke or waits has no row of judgment: the basket meets it as it always did
    judged = [c for c, row in zip(group, rows, strict=True) if "error" not in row]
    try:
        return rows, leave(judged, shared, _held["bars"], _held["pounds"])
    except (
        ArithmeticError,
        LookupError,
        AttributeError,
        TypeError,
        ValueError,
        OSError,
        MemoryError,
    ):
        #: a saving only: whatever breaks it, the basket judges what it was not handed
        return rows, Handed()


def _slices(task: Task, size: int) -> list[Task]:
    """A group cut to at most `SLICES_A_WORKER` runs of consecutive cells a worker, a task each
    (its own `Shared`), taken as each worker comes free: a slow line holds one slice."""
    group, rule_cells, tagged, was, now, folder = task
    step = max(1, math.ceil(len(group) / (size * SLICES_A_WORKER)))
    cut = range(0, len(group), step)
    return [(group[i : i + step], rule_cells, tagged, was[i : i + step], now, folder) for i in cut]


def _forgetting(job: Callable[[Any], Any], arg: Any) -> Any:
    """A worker's task, then each of `cell`'s memos whose bars only it holds dropped (pattern 26):
    it kept every line's bars a worker read for its whole pass (8 Dec EPON, a worker at 19 GB)."""
    done, memo = job(arg), cell._HASHED  #: the task's locals are gone
    memos = Counter(id(entry[0]) for entry in memo.values())
    alone = [at for at, e in memo.items() if sys.getrefcount(e[0]) - 1 <= memos[id(e[0])]]
    for at in alone:  #: `getrefcount` saw its own argument and the memos, nothing else
        del memo[at]
    return done


def _broke(c: Cell, tagged: tuple[int | str, int, bool], now: datetime, why: str) -> verdict.Row:
    """A cell's row when its worker broke (a MemoryError, a death, an idle group): a FAULT at rung
    `BROKE` that the set's 1% counts (L20), under the cell's own key; no judged key, so it is tried
    again next run."""
    head: dict[str, Any] = {"set": tagged[0], "cell": batch.row(c), "trials": tagged[1]}
    fault = {"answer": Answer.FAULT.name, "rungs": {BROKE: [Answer.FAULT.name, why]}}
    return head | fault | {"error": why, "tried": now.isoformat()}


def _rule(arg: Unit | Task) -> str:
    """The rule a task's argument works for: a unit's cell's, or a group's first cell's."""
    head = arg[0]
    return head.strategy if isinstance(head, Cell) else head[0].strategy


def _await(pool: Yielding, watch: Watch, future: Future[Any], rule: str) -> Any:
    """A future's result, or `Faulted`: once nothing has made progress for IDLE, or `Broke` when
    the pool did, either naming the rules the workers held. Never a longer wait."""
    while not wait([future], timeout=LOOK_EVERY).done:
        if watch.idle():
            stuck = frozenset(map(_rule, pool.held())) or frozenset({rule})
            raise Faulted(f"no progress for {IDLE:g} s, worker idle", stuck)
    try:
        return future.result()
    except BrokenExecutor as error:
        lost = frozenset(map(_rule, pool.held())) or frozenset({rule})
        raise Broke(f"{type(error).__name__}: {error}", lost) from error
    except Exception as error:  # noqa: BLE001 - the pool's own failure, named with its group
        raise Faulted(f"{type(error).__name__}: {error}", frozenset({rule})) from error


def _read(
    pool: Yielding, tasks: Sequence[Task], watch: Watch
) -> Iterator[tuple[Task, list[verdict.Row]]]:
    """Each task's rows, in the tasks' order, as its group ends: a rule's units are warmed
    `AHEAD` rules early, and its group is asked once all of them are done."""
    warm: dict[int, list[Future[None]]] = {}

    def start(n: int) -> None:
        if n < len(tasks):
            warm[n] = [pool.submit(_warm, u) for u in units(tasks[n][1], tasks[n][2][2])]

    for n in range(AHEAD):
        start(n)
    for n, task in enumerate(tasks):
        rule = _rule(task)
        for done in warm.pop(n):
            _await(pool, watch, done, rule)
        asked = [pool.submit(_group, part) for part in _slices(task, pool.size)]
        start(n + AHEAD)
        got = [_await(pool, watch, future, rule) for future in asked]
        for _, left in got:
            HANDED.firsts |= left.firsts
            HANDED.books |= left.books
        yield task, [row for rows, _ in got for row in rows]


def _append(out: BinaryIO, task: Task, rows: Sequence[verdict.Row], tally: Counter[str]) -> None:
    """Write a group's new rows and count them all."""
    for made, was in zip(rows, task[3], strict=True):
        row = was if made == was else made  #: a row kept comes back a copy: it is `was`
        if row is not was:
            out.write(json.dumps(row).encode() + b"\n")
            out.flush()
            os.fsync(out.fileno())
        ladder._count(tally, row, was)


def _write(
    pool: Yielding,
    left: list[Task],
    out: BinaryIO,
    tally: Counter[str],
    asking: tuple[Path, float],
    watch: Watch,
    suspects: frozenset[str],
) -> str | None:
    """Write each group's new rows as it ends, taking it off `left`; if the runner has asked,
    stop after that group, drop the unstarted warm-ups and the STOP file, and say why. A pool
    narrowed for `suspects` ends once every one of them is settled."""
    for task, rows in _read(pool, list(left), watch):
        _append(out, task, rows, tally)
        left.pop(0)
        watch.beat()
        why = _asked(*asking)
        if why:
            pool.shutdown(wait=False, cancel_futures=True)
            asking[0].unlink()
            return why
        if suspects and not suspects & {_rule(t) for t in left}:
            pool.kill()
            break
    return None


def _fault(
    left: list[Task],
    fault: Faulted,
    at: datetime,
    out: BinaryIO,
    tally: Counter[str],
) -> list[str]:
    """The faulted rules' groups taken off `left`, their cells saying why and when; a line each."""
    said = []
    for task in [t for t in left if _rule(t) in fault.rules]:
        rule, lines = _rule(task), sorted({c.line.symbol for c in task[0]})
        rows = [_broke(c, task[2], at, f"{rule} on {c.line.symbol}: {fault}") for c in task[0]]
        _append(out, task, rows, tally)
        few = (
            ", ".join(lines)
            if len(lines) <= FAULT_NAMES_LINES
            else f"{len(lines)} lines ({', '.join(lines[:FAULT_NAMES_LINES])}, ...)"
        )
        said.append(f"FAULT: {rule} on {few}: {fault}")
        left.remove(task)
    return said


def _again(left: list[Task], fault: Faulted, first: dict[str, str]) -> list[Faulted]:
    """Each rule the fault names that was not yet asked twice goes to the back of `left` and its
    first reason is kept; one that was is returned as its own fault, both reasons said. A rule the
    fault does not name is never moved (cause 15: one hung rule faulted 1,965 cells)."""
    new = {rule for rule in fault.rules if rule not in first}
    first |= dict.fromkeys(new, str(fault))
    back = [t for t in left if _rule(t) in new]
    left[:] = [t for t in left if _rule(t) not in new] + back
    return [
        Faulted(f"{first[rule]}; asked once more: {fault}", frozenset({rule}))
        for rule in sorted(fault.rules - new)
    ]


def _judge(
    fresh: Callable[[int], Yielding],
    size: int,
    left: list[Task],
    out: BinaryIO,
    tally: Counter[str],
    asking: tuple[Path, float],
    clocks: tuple[Callable[[], float], Callable[[], datetime]],
    heart: Heart,
) -> tuple[str | None, list[str]]:
    """Every group judged, on as many pools as faults ask (pattern 20: one fault never stops the
    set). A faulted group is asked once more, at the back; its second end is its FAULT. A break on
    more than one worker faults nothing: one worker takes up alone until the suspects are settled,
    so a break there names its one task. Why the runner stopped the pass, if it did, and a line
    naming each faulted group."""
    clock, faulted_at = clocks
    faults: list[str] = []
    suspects: frozenset[str] = frozenset()
    first: dict[str, str] = {}  #: each rule asked once more, and why it was
    while left:
        suspects &= {_rule(t) for t in left}
        pool = fresh(1 if suspects else size)
        with pool.pool:
            try:
                watch = Watch(pool.progress, clock, heart)
                why = _write(pool, left, out, tally, asking, watch, suspects)
                if why:
                    return why, faults
            except Faulted as fault:
                pool.kill()
                if not pool.beats.value:  #: no group's fault: no verdict is written over
                    raise RuntimeError(f"no ladder worker could start: {fault}") from fault
                if isinstance(fault, Broke) and pool.size > 1:
                    suspects = fault.rules
                else:
                    for ended in _again(left, fault, first):
                        faults += _fault(left, ended, faulted_at(), out, tally)
                    suspects = frozenset()  #: found: the normal size again
    return None, faults


def _tasks(todo: Sequence[Cell], last: ladder_kept.Kept, rest: tuple[Any, ...]) -> list[Task]:
    """A group per run of one rule's cells; `rest` is its tag and count, stamp and folder."""
    tagged, stamp, folder = rest
    tasks: list[Task] = []
    for rule, run_of in groupby(todo, key=lambda c: c.strategy):
        group = list(run_of)
        mine = [c for c in todo if c.strategy == rule]
        before = [last.get(tuple(batch.row(c))) for c in group]
        tasks.append((group, mine, tagged, before, stamp, folder))
    return tasks


def _pool(memory: Callable[[], tuple[int, int]], held: Held, size: int) -> Yielding:
    """A fresh pool of workers, each started by `_begin` with `held`, and its own heartbeat."""
    way = multiprocessing.get_context(START)
    beats = way.RawValue("q", 0)
    begin = (*held, beats, STACK_SECONDS)
    inner = ProcessPoolExecutor(size, mp_context=way, initializer=_begin, initargs=begin)
    return Yielding(inner, size, memory, beats)


def run(
    home: Path,
    make_bars: Callable[[], Bars],
    pounds: Rates,
    todo: Sequence[Cell] | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    plan: Plan = FIRST,
    size: int | None = None,
    memory: Callable[[], tuple[int, int]] = _memory,
    clock: Callable[[], float] = time.monotonic,
    faulted_at: Callable[[], datetime] = lambda: datetime.now(UTC),
    last: ladder_kept.Kept | None = None,
) -> str:
    """`ladder.run` on the pool: the same register, results file and keys; one line of counts.
    A group whose workers went idle or broke is a `FAULT:` line below it, the rest judged;
    a pass the runner's STOP cuts short raises `Stopped`. `last`: the caller's read."""
    if cell.code_version(module=ladder.ME) != cell.RUNGS[ladder.ME]:
        raise RuntimeError("the code on disk has changed since this process loaded it")
    todo = ladder.cells() if todo is None else todo
    results, count = ladder.begun(home, todo, plan)
    last = ladder_kept.Kept(results) if last is None else last  #: read once, by key
    last.compact()  #: 4 Dec: 814,057 lines for 29,861 cells, 1.2 GB parsed whole at each start
    stamp = now()
    folder = home / ladder.FOLDER
    stop, began = folder / STOP, time.time()
    _asked(stop, began)  #: a stale STOP goes now, before the first unit
    tasks = _tasks(todo, last, ((plan.tag, count, plan.pooled), stamp, folder))
    tally: Counter[str] = Counter()
    size = size or workers()
    fresh = partial(_pool, memory, (make_bars, pounds, folder))
    heart = Heart(folder / f"{plan.tag}.heartbeat.json", tasks, faulted_at, tally)
    with results.open("ab") as out, _stacks(folder, STACK_SECONDS):
        out.truncate(last.end)
        asking, clocks = (stop, began), (clock, faulted_at)
        why, faults = _judge(fresh, size, tasks, out, tally, asking, clocks, heart)
    last.refresh()  #: the pass's own rows indexed
    if why:
        raise Stopped(why)
    rate = heart.speed(clock())
    slow = (
        "" if rate is None or rate >= FLOOR else f" SLOW: {rate:,} cells an hour, under {FLOOR:,}."
    )
    return (
        f"ladder set {plan.tag} on {size} cores: {len(todo)} cells, judged against "
        f"{count} trials: {tally['judged']} judged now, {tally['kept']} kept from before, "
        f"{tally['error']} could not be judged and are tried again next run, "
        f"{tally['refused']} refused by the desk's sizing.{slow}"
    ) + "".join(f"\n{line}" for line in faults)
