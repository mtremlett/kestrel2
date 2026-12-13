"""sweep - THE GRID'S PASS: every strategy at every setting on every ticker of a list, each
cell kept by the versions of the code and the bars that made it, so a second pass runs only
what a change has touched.

A setting is a strategy the desk's engine can make (`strategy.STRATEGIES`): the grid is
trusted only where it matches that engine, so the pass runs whatever is registered there, the
published five today, and a setting added there is swept with no change here.

Each strategy is judged on its own declared universe (`Rule.declared.universe`, LAD-01): the
pass runs a strategy on the lines it declares, and `declared` lists them, then his held lines
(`universe.WATCHLIST`), each run by every daily rule of the book (`rulebook.held_cells`), its
trial entered in the folder's register (`TRIALS`) before any cell of the pass runs (B6). The
everything-on-everything grid (`--transfer`: every strategy on every ticker of the research
list, or of the store with `--held`) is a transfer study, never a verdict: it asks whether an
idea carries over, and no cell of it is judged on a line its strategy did not declare.

The unit handed to the auto-tune (`lab/tune.py`) is a ticker, not a cell: a worker reads one
ticker's bars once, runs every strategy on them and lets them go, so no worker ever holds the
universe. The bars are read as research reads them (`universe.read`), from the history database
alone: a ticker the store has parked for trading is studied too, on its longest run at one
scale of price.

Each ticker has a journal of its own, in its venue's folder since one symbol can be two
companies, written by the batch service: one worker at a time holds a ticker, so one process
at a time works on a journal. A cell that fails is recorded with its error and tried again
on the next pass. A ticker whose worker dies is named, and its cells are counted as undone.
One pass at a time works on a folder of journals: a pass holds the folder's lock, which the
system lets go if the pass dies, and a second pass on it is refused.

The week (`python -m lab.sweep STORE KEPT DATA --days 7`) is pass after pass, one starting
each hour until one has ended that many days after the first began, each over the declared
universe from the archive's first day to that day, and each in a process of its own, so a pass
runs the code on disk that hour and a pass that dies costs the week only itself. Every pass
is one line of `week.jsonl` in the data folder, its count or the error that ended it, and
`unbroken` reads from that log how long the grid has run without stopping: seven days of it
is the proof. A pass that failed, or held no cell at its end, or started more than a pause
after the one before it ended, is where a run stops. A pass still running at LIMIT is ended,
its workers with it, and logged as failed: a pass that hangs costs the week only itself too.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache, partial
from pathlib import Path
from typing import IO, Any

from desk import archive, bars, venues
from desk.lines import NO_TAX, STAMP_DUTY, Line
from desk.store import Bar
from desk.strategy import STRATEGIES, VARIANTS
from lab import batch, chain, rulebook, trials, tune, universe
from lab.cell import Cell

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

PAUSE = timedelta(hours=1)  #: from one pass's start to the next's, in the week
LIMIT = timedelta(hours=48)  #: the longest a pass may run: a full sweep fits a weekend (LAD-10)
WEEK, LOCK, TRIALS = "week.jsonl", "pass.lock", "held.trials.jsonl"
HOLDER = "pass.holder"  #: beside the lock: the holding pass's process id and UTC start
HIS_ASKED = "His held lines, each by every daily rule of the book: the grid's pass"  #: the question
HOME = Path(__file__).parents[1]  #: the clone whose code a pass runs
COUNTS = ("cells", "ran", "kept", "failed", "undone")


@dataclass(frozen=True)
class Pass:
    report: tune.Report[Line]  #: the auto-tune's: its peaks, and each ticker whose worker died
    cells: int
    ran: int  #: run in this pass, and their records kept
    kept: int  #: held already under their code and their bars, so not run again
    failed: int  #: recorded with their error, and run again on the next pass
    undone: int  #: on a ticker whose worker died: no outcome in this pass
    seconds: float = 0.0  #: how long the pass took by the clock: a full sweep fits a weekend
    why: tuple[tuple[str, int], ...] = ()  #: the commonest errors of the failed cells, each counted


def declared() -> tuple[Line, ...]:
    """Every line some strategy declares, in the order they declare them, then his held
    lines: each once."""
    mine = (line for rule in STRATEGIES.values() for line in rule.declared.universe)
    return tuple(dict.fromkeys((*mine, *universe.WATCHLIST)))


@lru_cache(maxsize=1)
def his(start: date, end: date) -> tuple[Cell, ...]:
    """His held lines by every daily rule (`rulebook.held_cells`), made once a window."""
    return rulebook.held_cells(start, end)


def cells(line: Line, start: date, end: date, transfer: bool = False) -> tuple[Cell, ...]:
    """The strategies that declare the ticker, then their variants, then, on a line he holds,
    every daily rule of the book, each over one window; with transfer, the five alone, for the
    transfer study."""
    if transfer:
        return tuple(Cell(name, line, start, end) for name in STRATEGIES)
    book = {**STRATEGIES, **VARIANTS}
    made = (
        Cell(name, line, start, end)
        for name, rule in book.items()
        if line in rule.declared.universe
    )
    held = (c for c in his(start, end) if c.line == line) if line in universe.WATCHLIST else ()
    return tuple(dict.fromkeys((*made, *held)))


def held(root: Path) -> tuple[Line, ...]:
    """Every ticker the research store at root holds bars for, venue by venue, in order. One
    on the research list is its own line; any other is plain (no leverage), quoted in its
    venue's currency, and a London share pays stamp duty, as the list's shares do."""
    known = {(line.symbol, line.venue): line for line in universe.UNIVERSE}
    money = {"LSE": ("GBP", STAMP_DUTY), "US": ("USD", NO_TAX)}
    return tuple(
        known.get((path.stem, venue), Line(path.stem, venue, *money[venue][:1], 1, money[venue][1]))
        for venue in sorted(venues.RULES)
        for path in sorted((root / venue).glob("*.csv"))
        if not path.stem.endswith(".faults")  # a note beside the bars, never a ticker
    )


def journal(kept: Path, line: Line) -> Path:
    """Where a ticker's cells are kept: its venue's folder, as its bars are."""
    return kept / line.venue / f"{line.symbol}.jsonl"


def reader(path: Path) -> Callable[[Line], tuple[Bar, ...]]:
    """A ticker's bars from the history database beside the live file at path, one ticker's
    at a time (a read that fails is tried, and fails, for each cell)."""

    @lru_cache(maxsize=1)
    def bars(line: Line) -> tuple[Bar, ...]:
        return universe.read(path, line).bars

    return bars


def work(
    path: Path, kept: Path, start: date, end: date, lines: Sequence[Line], transfer: bool = False
) -> None:
    """A worker's work: each ticker's bars read once from the history database at path, every
    strategy run on them, each outcome kept in the ticker's journal as it finishes."""
    bars = reader(path)
    for line in lines:
        journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
        batch.run(cells(line, start, end, transfer), bars, journal(kept, line))


def _tally(
    todo: dict[Line, tuple[Cell, ...]], kept: Path, before: Sequence[int], report: tune.Report[Line]
) -> Pass:
    """The pass counted from each cell's last line in its journal, which is its outcome
    now: failed, or a record, run in this pass unless the journal held it before. A cell the
    pass wrote no line for, on a ticker whose worker died, is undone; so is one with no line."""
    fates: Counter[str] = Counter()
    why: Counter[str] = Counter()
    for (line, group), had in zip(todo.items(), before, strict=True):
        held: set[tuple[Any, ...]] = set()
        last: dict[tuple[str, ...], tuple[bool, dict[str, Any]]] = {}
        for n, outcome in enumerate(batch.stream(journal(kept, line))):
            if n < had:
                held.add((*outcome["cell"], outcome["code"], outcome.get("data")))
            last[tuple(outcome["cell"])] = (n >= had, outcome)
        for name in (tuple(batch.row(todo)) for todo in group):
            new, row = last.get(name, (False, {}))
            if not row or (line in report.died and not new):
                fates["undone"] += 1
            elif "error" in row:
                fates["failed"] += 1
                why[row["error"]] += 1
            else:
                known = (*name, row["code"], row["data"]) in held
                fates["kept" if known else "ran"] += 1
    counts = {name: fates[name] for name in COUNTS[1:]}
    return Pass(report, sum(map(len, todo.values())), **counts, why=tuple(why.most_common(3)))


def alone(kept: Path) -> IO[bytes]:
    """The folder of journals held for one pass, by a lock the system lets go if it dies."""
    kept.mkdir(parents=True, exist_ok=True)
    lock = (kept / LOCK).open("ab")
    try:
        if sys.platform == "win32":
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as held:
        lock.close()
        note = kept / HOLDER
        who = note.read_text("utf-8").strip() if note.exists() else ""  # bounded: one short line
        raise RuntimeError(
            f"another pass is at work on {kept}: held by {who or 'holder unknown'}"
        ) from held
    (kept / HOLDER).write_text(f"pid {os.getpid()} since {datetime.now(UTC).isoformat()}", "utf-8")
    return lock


def entered(register: Path, cells: Sequence[Cell]) -> None:
    """Each held cell of the pass entered as a trial of its register, before any is run (B6)."""
    if not cells:
        return
    if not register.exists():
        trials.start(register)
        trials.ask(register, HIS_ASKED)
    trials.enter(register, HIS_ASKED, map(trials.name, cells))


def run(
    lines: Sequence[Line],
    path: Path,
    kept: Path,
    start: date,
    end: date,
    machine: tune.Machine,
    data: Path,
    threads: int,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    transfer: bool = False,
) -> Pass:
    """One pass over the lines, whose bars the history database at path holds: every cell (of
    the strategies declaring the line, or all of them for a transfer study) from
    start to end run under the auto-tune or found kept, in the journals under kept. The
    auto-tune's flag and log are written in data. A ticker listed twice is refused: two
    workers would hold its one journal; so is a pass on a folder another pass holds."""
    twice = [f"{line.symbol} on {line.venue}" for line, n in Counter(lines).items() if n > 1]
    if twice:
        raise ValueError(f"listed more than once: {', '.join(twice)}")
    todo = {line: cells(line, start, end, transfer) for line in lines}
    with alone(kept):
        began = clock()
        before = [batch.count(journal(kept, line)) for line in lines]
        entered(
            kept / TRIALS,
            [] if transfer else [c for c in his(start, end) if c in todo.get(c.line, ())],
        )
        each = partial(work, path, kept, start, end, transfer=transfer)
        report = tune.run(lines, each, machine, data, threads, clock)
        done = _tally(todo, kept, before, report)
        return replace(done, seconds=(clock() - began).total_seconds())


def fresh(root: Path, kept: Path, data: Path, limit: timedelta = LIMIT) -> dict[str, Any]:
    """One pass in a process of its own, on the code then on disk: its count, or the error
    that ended it. A pass still running at the limit is ended. Its words go to files, not
    pipes: a pipe would wait on for any worker the ended pass left holding it."""
    command = [sys.executable, "-m", "lab.sweep", str(root), str(kept), str(data)]
    seconds = limit.total_seconds()
    with tempfile.TemporaryFile("w+") as out, tempfile.TemporaryFile("w+") as err:
        try:
            done = subprocess.run(  # noqa: S603
                command, cwd=HOME, stdout=out, stderr=err, check=False, timeout=seconds
            )
        except subprocess.TimeoutExpired:
            return {"error": f"TimeoutExpired: ended at its limit of {limit}"}
        out.seek(0)
        err.seek(0)
        counted, said = out.read().splitlines(), err.read().strip().splitlines()
    if done.returncode:
        return {"error": (said or [f"exit code {done.returncode}"])[-1]}
    counts: dict[str, Any] = json.loads(counted[-1])
    return counts


def behind(home: Path) -> dict[str, str] | None:
    """Brings the clone at home forward to origin's main, then None: a pass runs the code at
    its own home (the week's clone ran pre-#1210 code and failed 2,810 cells an hour), and
    main moves every ten minutes, so a clone only checked went stale within the week's first
    hour (R-RUNNER-582). The error, by name, when it cannot be brought forward."""
    git = ["git", "-C", str(home)]
    subprocess.run([*git, "fetch", "--quiet", "origin", "main"], check=True)  # noqa: S603
    merge = [*git, "merge", "--ff-only", "--quiet", "origin/main"]
    if subprocess.run(merge, check=False).returncode:  # noqa: S603
        return {"error": f"StaleClone: {home} cannot be brought forward to origin/main: no pass"}
    return None


def current(root: Path, kept: Path, data: Path) -> dict[str, Any]:
    """One pass, only on a clone holding all of main's code: else the refusal, by name."""
    return behind(HOME) or fresh(root, kept, data)


def week(
    once: Callable[[], dict[str, Any]],
    data: Path,
    days: float,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    wait: Callable[[float], None] = time.sleep,
) -> None:
    """Pass after pass, one starting each PAUSE, or as the last ends if that is later, until
    one has ended that many days after the first began: so a week nothing stops shows its
    whole length in its log, from its first pass's start to its last one's end. Each pass
    is a line of that log in data, with its count or its error. A pass that fails, or raises
    (the week stopped unlogged between 15 and 21 November), is logged and the week carries on."""
    end: datetime | None = None
    while True:
        started = clock()
        end = end or started + timedelta(days=days)
        try:
            counts = once()
        except Exception as error:  # noqa: BLE001 - a pass that raises is logged, not the week's end
            counts = {"error": f"{type(error).__name__}: {error}"}
        ended = clock()
        times = {"started": started.isoformat(), "ended": ended.isoformat()}
        with (data / WEEK).open("a", encoding="utf-8") as log:
            log.write(json.dumps({**times, **counts}) + "\n")
        if ended >= end:
            return
        wait(max(0.0, (started + PAUSE - ended).total_seconds()))


def unbroken(data: Path) -> timedelta:
    """The longest the week's log shows the grid running without stopping: from one pass's
    start to a later one's end, where no pass failed or ended holding no cell, and none
    started more than a PAUSE after the one before it ended."""
    best, last = timedelta(0), datetime.min.replace(tzinfo=UTC)
    first: datetime | None = None  #: where the run now being read began
    for row in batch.rows(data / WEEK):
        started, ended = (datetime.fromisoformat(row[at]) for at in ("started", "ended"))
        if "error" in row or not row["ran"] + row["kept"]:
            first = None
            continue
        if first is None or started - last > PAUSE:
            first = started
        best, last = max(best, ended - first), ended
    return best


def workers(now: datetime) -> int:
    """Threads for a pass: all but one of the PC's while London is shut, all but two while
    its session is open (one calendar, desk.venues); never fewer than one."""
    free = 2 if venues.open_at("LSE", now) else 1
    return max(1, (os.cpu_count() or 2) - free)


def summary(done: Pass) -> dict[str, Any]:
    """A pass's log line: its counts, the tickers whose worker died, and the commonest
    errors of its failed cells, so a cell failing every pass says why in the log."""
    died = [f"{line.symbol} on {line.venue}" for line in done.report.died]
    counts = {name: getattr(done, name) for name in (*COUNTS, "seconds")}
    return {**counts, "died": died, "why": [list(pair) for pair in done.why]}


def main(argv: Sequence[str]) -> None:
    """One pass over the declared universe from the archive's first day to today, its count
    written out; with --transfer, the transfer study over the research list, or with --held
    over every ticker the store holds; or, given a number of days, the week."""
    parser = argparse.ArgumentParser(description="the grid's pass, or its week")
    for name in ("store", "kept", "data"):  # absolute: a pass's process starts elsewhere
        parser.add_argument(name, type=lambda folder: Path(folder).resolve())
    parser.add_argument("--days", type=float, default=0)
    parser.add_argument("--held", action="store_true", help="transfer study: all the store holds")
    parser.add_argument("--transfer", action="store_true", help="transfer study: research list")
    args = parser.parse_args(argv)
    if args.days:
        return week(partial(current, args.store, args.kept, args.data), args.data, args.days)
    window, threads = (archive.SINCE, datetime.now(UTC).date()), workers(datetime.now(UTC))
    folders = (args.data / bars.LIVE, args.kept)  # the bars from the one door, never the store
    study = args.held or args.transfer
    lines = held(args.store) if args.held else universe.UNIVERSE if study else declared()
    done = run(lines, *folders, *window, tune.windows(), args.data, threads, transfer=study)
    chain.main({"KESTREL2_DATA": str(args.data)})  # its lines first: the count stays the last
    died = [f"{line.symbol} on {line.venue}" for line in done.report.died]
    counts = {name: getattr(done, name) for name in (*COUNTS, "seconds")}
    sys.stdout.write(json.dumps({**counts, "died": died}) + "\n")
    return None


if __name__ == "__main__":
    main(sys.argv[1:])
