"""trawl - THE PASS: `python -m lab.trawl <preset> STORE KEPT DATA` runs every row of the spec
book at the preset's settings (`lab.presets`), on the lines its rule declares and on every line
the store holds, at every span the row trades, through the grid's auto-tune: a ticker to a worker,
each cell kept by its code's and its bars' versions (`lab.batch`), so a second pass runs only
what a change has touched (LAD-13, BT-04).

EVERY SETTING IS A TRIAL BEFORE ITS RUN (LAD-12, BT-08). `plan` makes the cells and the names
of the trials together, and `run` enters the trials in the register (`lab.trials`, in the data
folder) before it hands the first cell to a worker: a cell that fails or never runs has been
counted already. A row's trials are one question, `trawl <row>`, opened once. A setting is
run once under each stop overlay (`presets.Overlay`: its own exit with none, then his three
stops' blocks laid over it), one cell and one trial each, so the correction counts every stop
that ran. A row with no ranges is run as written, one trial. A row trades the span its
rule declares (`Declared.bar`): today the daily one, the only one the cell can run.

EVERY HELD LINE, A SHARE A PASS (his 12 Dec "all tickers"). `lines` gives every held line;
`share` takes PASS_LINES of them a pass, oldest asked first, so each pass ends and the next takes
up the rest (`remember` marks them in `<preset>.asked.json` beside the journals, after the pass).
The trials of every line are entered before the first pass, so a winner is corrected for the whole
search; the board pools each setting over the lines done so far (`trawl_board.Pool`) and names
how many (`Winner.lines`).

THE BOARD (LAD-04, B6). A pass whose every line finished is read back as each row's surface on
each line (`trawl_board.surfaces`), each surface judged after costs against its row's whole trial
count (`trawl_board.judge`), and the board written beside the register, where set TRAWL reads it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import time
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import cache, partial
from pathlib import Path

from desk import archive, bars
from desk.command import CAPITAL
from desk.lines import Line
from desk.orders import Settings
from desk.spans import DAILY
from desk.store import Bar
from lab import (
    basket,
    batch,
    folds,
    history_bars,
    ladder,
    ladder_set_epon,
    presets,
    published,
    rulebook,
    rung,
    shuffled_search,
    sweep,
    trawl_board,
    trawl_resume,
    trials,
    tune,
    variants,
)
from lab.cell import Cell, Record
from lab.cell import run as replay
from lab.ladder_set_trawl import BOARD, TRIALS
from lab.plateau import Grid, Setting
from lab.rung import Verdict
from lab.spec import Reads, Spec, SpecRule
from lab.universe import UNIVERSE, WATCHLIST

SEED = 1  #: the draw of the interior values: fixed, so a second pass is the first's cells
Go = Callable[[Sequence[Line], Callable[[Sequence[Line]], None]], tune.Report[Line]]
Pooling = Callable[[Sequence[Line]], tuple[trawl_board.Walk, trawl_board.Rerun]]
Judging = tuple[trawl_board.Judge, trawl_board.Walk, trawl_board.Rerun, Pooling]
Searched = Callable[[str, Grid, shuffled_search.Stops], Decimal]  #: a winner's shuffled share
MOST_CELLS = 150  #: a row of more cells on a line is not asked its shuffled share (the hour)
NOT_ASKED = "not asked"
PASS_WINDOW = (archive.SINCE, ladder.END)  #: the one window every cell, plan and line list shares
PASS_LINES = 300  #: the lines one pass takes: the pass ends, the next takes up the rest
FAULT = "fault: "  #: a board row whose judging raised: counted apart from the refusals
#: what one line's judging may raise: a refusal in words, a store's bad or missing row or rate,
#: a sum that cannot be made, a locked or broken database (`StoreWait`), a read that finds no
#: bar (`universe.read`'s FileNotFoundError); a bug stays loud
DIED = "its worker died running it alone"  #: a line whose worker died: no row judged
UNTAKEN = "but set TRAWL's store does not hold the line"  #: a win the ladder cannot take
CANNOT_JUDGE = "the first rung cannot judge it: "  #: a refusal the counts keep the why of
JUDGING_FAULTS = (ValueError, LookupError, ArithmeticError, sqlite3.Error, OSError)


@dataclass(frozen=True)
class Plan:
    """What a pass will do: its cells by line, and the trials to count before the first runs."""

    cells: Mapping[Line, tuple[Cell, ...]]  #: each line's cells, a setting once whatever its stop
    trials: Mapping[str, tuple[str, ...]]  #: each question (a row's) and every trial under it


def settings(spec: Spec, preset: presets.Preset) -> dict[str, tuple[presets.Overlay, ...]]:
    """The strategy names the row's pass runs, each with the stops tried over it; a row with
    no ranges is its own one name, with no stop laid over it."""
    if not spec.ranges:
        return {spec.name: (presets.Overlay.NONE,)}
    named = {v.setting: v.spec.name for v in variants.variants(spec)}
    made: dict[str, list[presets.Overlay]] = {}
    for one in presets.settings(spec, preset, SEED):
        made.setdefault(named[one.values], []).append(one.stop)
    ranged = any("stop" in places.split("+") for places, _ in spec.ranges)
    #: a row that ranges its own stop has no stop to lay over it: each setting runs as written
    return {
        name: (presets.Overlay.NONE,) if ranged else tuple(stops) for name, stops in made.items()
    }


def stopped(name: str, stop: presets.Overlay) -> str:
    """The strategy a setting runs under a stop: its own name with none, else the name with
    his stop's block laid over it (`rulebook.rule` makes it), so the trial is that cell's."""
    return name if stop is presets.Overlay.NONE else f"{name}|{presets.STOP_BLOCKS[stop][0]}"


def daily_rows(book: Mapping[str, Spec]) -> dict[str, Spec]:
    """The book's rows the one daily door names and that read their own line's prices; a rule on
    other bars (a ratio, a breadth) is never run or counted on share prices."""
    door = rulebook.daily()
    return {n: s for n, s in book.items() if s.name in door and s.reads is Reads.OWN}


def unjudgeable(book: Mapping[str, Spec]) -> dict[str, str]:
    """Each ranged row whose rule the first rung cannot judge, and why (`unproven`, one proof a
    row): such a row is never run, so its trials are never entered, and the board names it."""
    return {
        row: why for row, spec in book.items() if spec.ranges and (why := unproven(row)) is not None
    }


def plan(
    book: Mapping[str, Spec],
    preset: presets.Preset,
    lines: Sequence[Line],
    start: date,
    end: date,
    left: Collection[str] = (),
) -> Plan:
    """Every cell of the pass and every trial it will try, from the book's rows and the lines,
    but for the `left` rows (`unjudgeable`: the first rung cannot judge them)."""
    cells: dict[Line, list[Cell]] = {line: [] for line in dict.fromkeys(lines)}
    asked: dict[str, list[str]] = {}
    for row, spec in daily_rows(book).items():
        if row in left:
            continue
        for name, stops in settings(spec, preset).items():
            for line, made in cells.items():
                ran = [Cell(stopped(name, s), line, start, end, span=DAILY) for s in stops]
                made.extend(ran)
                asked.setdefault(f"trawl {spec.name}", []).extend(map(trials.name, ran))
    return Plan(
        {line: tuple(made) for line, made in cells.items()}, {q: tuple(t) for q, t in asked.items()}
    )


def opened(register: Path, question: str) -> None:
    """The question asked of the register once: a second pass finds it open and adds to it."""
    try:
        trials.count(register, question)
    except ValueError:  # "never asked" is the register's one word for a new question
        trials.ask(register, question)


def hours_left(done: int, total: int, seconds: float) -> float | None:
    """The hours the cells not yet done will take at the rate so far; None before any is done."""
    return (total - done) * seconds / done / 3600 if done and seconds > 0 else None


def tick(progress: Path, line: Line, cells: int, now: float, total: int) -> str:
    """Mark a ticker finished in the pass's progress folder (an empty file named for its venue,
    symbol and cells: one writer a name, so workers never share a write, and a ticker run
    twice is one mark) and say the pass's cells done, rate and hours left (A4). The start
    is the folder's own `start` file. Cells kept by an earlier pass finish fast and count,
    so a resumed pass reads hopeful."""
    (progress / f"{line.venue}.{line.symbol}.{cells}").touch()
    marks = [
        int(mark.name.rsplit(".", 1)[1]) for mark in progress.iterdir() if mark.name != "start"
    ]  # bounded: one mark a ticker, the folder made anew each pass
    done, seconds = sum(marks), now - (progress / "start").stat().st_mtime
    left = hours_left(done, total, seconds)
    rate = f"{done / seconds:.2f} cells/s, {left:.1f} h left" if left is not None else "no rate yet"
    return f"trawl {progress.stem}: {done}/{total} cells, {rate}"


def work(
    path: Path,
    kept: Path,
    cells: Mapping[Line, tuple[Cell, ...]],
    progress: Path,
    lines: Sequence[Line],
) -> None:
    """A worker's work: each ticker's bars read once from the history database at path, its
    cells run on them, each outcome kept in the ticker's journal as it finishes, and the
    pass's progress said after each ticker."""
    read = sweep.reader(path)
    total = sum(len(made) for made in cells.values())
    for line in lines:
        sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
        batch.run(cells[line], read, sweep.journal(kept, line))
        sys.stderr.write(tick(progress, line, len(cells[line]), time.time(), total) + "\n")


def home(kept: Path, preset: presets.Preset) -> Path:
    """The folder of one preset's journals; the one register serves every preset."""
    return kept / preset.name.lower()


def run(
    made: Plan,
    preset: presets.Preset,
    register: Path,
    path: Path,
    kept: Path,
    go: Go,
) -> tune.Report[Line]:
    """One pass of the plan its caller made once: the trials of every setting entered, then
    every cell run through `go` (the auto-tune), in journals under kept for this preset; a
    second pass on them is refused."""
    for question, names in made.trials.items():
        opened(register, question)
        trials.enter(register, question, names)
    mine = home(kept, preset)
    mine.mkdir(parents=True, exist_ok=True)
    progress = mine.with_suffix(".progress")
    with sweep.alone(mine):
        if progress.exists():
            shutil.rmtree(progress)  # an earlier pass's marks, cleared under the lock
        progress.mkdir()
        (progress / "start").touch()
        return go(list(made.cells), partial(work, path, mine, made.cells, progress))


def stamped(read: Callable[[Line], Sequence[Bar]], rates: rung.Rates) -> Callable[[Line], str]:
    """A line's bars and the window's pound rates as one name, so a row kept on other bars or
    rates is judged again; a day past the window's end prices nothing."""
    priced = repr(sorted((day, rate) for day, rate in rates.items() if day <= PASS_WINDOW[1]))
    return lambda line: hashlib.sha256((priced + repr(read(line))).encode()).hexdigest()


def searching(read: Callable[[Line], Sequence[Bar]], rates: rung.Rates) -> Searched:
    """How often the search a winner came from does as well on shuffled history
    (`shuffled_search.share`), each cell judged by the first rung after costs."""
    settings = Settings(CAPITAL)

    def judge(made: Cell, shuffled: Sequence[Bar]) -> rung.Verdict:
        return rung.judge(replay(made, shuffled), shuffled, settings, rates)

    def asked(row: str, grid: Grid, stops: shuffled_search.Stops) -> Decimal:
        first = next(iter(next(iter(stops.values())).values()))
        return shuffled_search.share(row, grid, stops, read(first.line), judge)

    return asked


def luck_asked(
    one: trawl_board.Winner | trawl_board.Refused,
    spec: Spec,
    tried: Mapping[str, Mapping[Setting, Verdict]],
    searched: Searched | None,
) -> trawl_board.Winner | trawl_board.Refused:
    """A winner with its share of shuffled searches as good: information only, no answer moves.
    A refusal is never asked; a pooled winner, or a row over MOST_CELLS cells (it would pass the
    hour), is NOT_ASKED; with no `searched` handed in, the board is as it was."""
    if searched is None or not isinstance(one, trawl_board.Winner):
        return one
    stops = {s: {k: v.key.cell for k, v in surface_.items()} for s, surface_ in tried.items()}
    if one.kind != trawl_board.TICKER or sum(map(len, stops.values())) > MOST_CELLS:
        return replace(one, shuffled=NOT_ASKED)
    return replace(one, shuffled=str(searched(one.row, tuple(spec.ranges.values()), stops)))


def lapped(spent: dict[str, float], part: str, since: float) -> float:
    """Add the seconds since `since` to a part of the board step; the moment now."""
    now = time.monotonic()
    spent[part] += now - since
    return now


def tell(text: str) -> None:
    """One line of a pass's progress, said at once: a run that is ended keeps it."""
    sys.stderr.write(f"{text}\n")
    sys.stderr.flush()


def say(text: str) -> None:
    """One line of the board step's progress."""
    tell(f"trawl board: {text}")


def cause(reason: str) -> str:
    """A refusal's reason without the figures and settings that differ from line to line; the
    first rung's (`CANNOT_JUDGE`) keeps why."""
    if reason.startswith(CANNOT_JUDGE):
        return CANNOT_JUDGE + cause(reason.removeprefix(CANNOT_JUDGE))
    if reason.endswith(UNTAKEN):
        return f"won, {UNTAKEN}"
    return re.sub(r"^\d+ of \d+ |(?<=yearly Sharpe) \S+", "", re.split(r"[:,]| \(", reason)[0])


def counts(made: Sequence[trawl_board.Winner | trawl_board.Refused], failed: int) -> str:
    """The board's one line of counts, its refusals by cause; faults counted apart."""
    refusals = (one for one in made if isinstance(one, trawl_board.Refused))
    reasons = [one.reason.replace(f"{one.row}: ", "", 1) for one in refusals]
    causes = Counter(cause(why) for why in reasons if not why.startswith(FAULT))
    refused = sum(causes.values())
    said = (
        f"trawl board: {len(made) - len(reasons)} winners, {refused} refused, "
        f"{len(reasons) - refused} faulted, {failed} cells failed"
    )
    by = "; ".join(f"{why} {n}" for why, n in causes.most_common())
    return f"{said}; refused by cause: {by}" if by else said


def board(
    book: Mapping[str, Spec],
    cells: Mapping[Line, Sequence[Cell]],
    register: Path,
    kept: Path,
    judging: Judging,
    died: Sequence[Line],
    taken: Collection[str],
    searched: Searched | None = None,
    bars_of: Callable[[Line], str] = lambda _: "",
) -> str:
    """The pass's board written beside its register: each died line's rows a FAULT (its journal
    is partial, `DIED`), never the end of the other lines' board (pattern 20): each row on each
    line judged by itself (`judged`), its family the row's every look in the register, as set
    TRAWL counts it (`trials.family`). A winner on a line set TRAWL does not take (taken: its
    store's lines, `SYMBOL.VENUE`) is refused in words, for set TRAWL refuses a board that holds
    one. Each line's rows are kept as they are judged (`trawl_resume`), under its journal, the
    code, its bars and rates (`bars_of`) and what else judged them, so a stopped step takes up
    there. Its one line of counts is returned."""
    made: list[trawl_board.Winner | trawl_board.Refused] = []
    whole: dict[str, dict[str, trawl_board.Pool]] = {}  #: by row, stop: the lines pooled so far
    failed, journal, rows = 0, partial(sweep.journal, kept), families(book, register)
    refusals = unjudgeable(book)  # one proof a row
    judge = partial(line_rows, book, rows, refusals, judging, taken, searched)
    asked = [(r, n, sorted(v), repr(book[r])) for r, (n, v) in rows.items()], trawl_resume.code()
    for number, (line, planned) in enumerate(cells.items(), 1):  # a line's rows together
        on = f"{line.symbol}.{line.venue}"
        if line in died:  # its journal is partial: each row its FAULT, the other lines judged
            made += [trawl_board.Refused(on, row, f"{FAULT}{DIED}") for row in rows]
            continue
        spent = dict.fromkeys(("judged", "pooled", "shuffled"), 0.0)
        fresh = partial(judge, line, planned, journal, spent)
        read = (sorted(refusals.items()), searched is None, on in taken, planned, asked)
        found = taken_up(journal(line), partial(bars_of, line), read, fresh)
        for row, one, short, tried in found:
            since = time.monotonic()
            again = partial(reread, row, book[row], cells, journal, judging[0])
            keep(whole.setdefault(row, {}), line, tried, again)
            lapped(spent, "pooled", since)
            made.append(one)
            failed += short
            del tried
        parts = ", ".join(f"{part} {seconds:.0f}s" for part, seconds in spent.items())
        say(f"line {number} of {len(cells)}, {on}: {parts}")
    since = time.monotonic()
    made += pooled(book, whole, rows, refusals, judging, searched)
    say(f"pooled rows judged in {time.monotonic() - since:.0f}s")
    trawl_board.write(register.parent / BOARD, made)
    trawl_resume.forget(map(journal, cells))
    return counts(made, failed)


def line_rows(
    book: Mapping[str, Spec],
    rows: Mapping[str, tuple[int, set[str]]],
    refusals: Mapping[str, str],
    judging: Judging,
    taken: Collection[str],
    searched: Searched | None,
    line: Line,
    planned: Sequence[Cell],
    journal: Callable[[Line], Path],
    spent: dict[str, float],
) -> Iterator[trawl_resume.Row]:
    """Each row of the book judged on one line, the line's journal read at its first row."""
    read = cache(partial(trawl_board.outcomes, journal(line)))
    for row, (family, names) in rows.items():
        since = time.monotonic()
        todo = [c for c in planned if c.strategy.partition("|")[0] in names]
        one, short, tried = judged(
            row, book[row], line, todo, read, family, judging, refusals.get(row)
        )
        since = lapped(spent, "judged", since)
        if isinstance(one, trawl_board.Winner) and one.line not in taken:
            one = trawl_board.Refused(one.line, row, f"won {one.setting}, {UNTAKEN}")
        one = luck_asked(one, book[row], tried, searched)
        lapped(spent, "shuffled", since)
        yield row, one, short, tried


def taken_up(
    journal: Path,
    bars_of: Callable[[], str],
    read: object,
    fresh: Callable[[], Iterator[trawl_resume.Row]],
) -> Iterator[trawl_resume.Row]:
    """A line's rows: those an earlier step kept from the same journal, bars and whatever else
    was `read`, else judged `fresh` and kept; a line with no journal keeps nothing."""
    if not journal.is_file():
        return fresh()
    under = trawl_resume.key(journal, bars_of(), read)
    return trawl_resume.rows(journal, under, fresh, unfaulted)


def unfaulted(found: trawl_resume.Row) -> bool:
    """A row whose judging faulted is never kept: the next step asks it again."""
    one = found[1]
    return not (isinstance(one, trawl_board.Refused) and one.reason.startswith(FAULT))


def pooled(
    book: Mapping[str, Spec],
    whole: Mapping[str, Mapping[str, trawl_board.Pool]],
    rows: Mapping[str, tuple[int, set[str]]],
    refusals: Mapping[str, str],
    judging: Judging,
    searched: Searched | None,
) -> list[trawl_board.Winner | trawl_board.Refused]:
    """Each ranged row's generic board row (`generic`), its shuffled share said `NOT_ASKED`."""
    return [
        luck_asked(
            generic(row, spec, whole.get(row, {}), rows[row][0], judging[3], refusals.get(row)),
            spec,
            {},
            searched,
        )
        for row, spec in book.items()
        if spec.ranges
    ]


def families(book: Mapping[str, Spec], register: Path) -> dict[str, tuple[int, set[str]]]:
    """Each row's family (one register read a row) and its strategies' names."""
    return {
        row: (len(trials.family([register], row)), {v.spec.name for v in variants.variants(spec)})
        if spec.ranges
        else (0, {spec.name})
        for row, spec in book.items()
    }


def unproven(row: str) -> str | None:
    """The first rung's refusal of a row's rule (`published.proven`, asked once a row), or None."""
    try:
        published.proven(row)
    except ValueError as why:
        return str(why)
    return None


def judged(
    row: str,
    spec: Spec,
    line: Line,
    todo: Sequence[Cell],
    read: Callable[[], trawl_board.Outcomes],
    family: int,
    judging: Judging,
    refusal: str | None,
) -> tuple[trawl_board.Winner | trawl_board.Refused, int, Mapping[str, Mapping[Setting, Verdict]]]:
    """One row on one line, its cells that failed or never ran, and its whole surfaces by stop
    (none when it has none). Each stop is its own surface (`surface`), judged against the row's
    whole family, and the one that won is the line's (`chosen`). Refused in words: a row with no
    ranges, a rule the first rung cannot judge (its `refusal`, from `unproven`)."""
    on = f"{line.symbol}.{line.venue}"
    if not spec.ranges:
        return trawl_board.Refused(on, row, "a row with no ranges has no surface"), 0, {}
    if refusal is not None:  #: the first rung's own refusal of the rule, before any cell
        return trawl_board.Refused(on, row, f"{CANNOT_JUDGE}{refusal}"), 0, {}
    by_stop: dict[str, list[Cell]] = {}
    for one in todo:
        by_stop.setdefault(one.strategy.partition("|")[2], []).append(one)
    made = {
        stop: surface(row, spec, line, cells, stop, read, family, judging)
        for stop, cells in (by_stop or {"": []}).items()
    }
    return (
        chosen([m[0] for m in made.values()]),
        sum(m[1] for m in made.values()),
        {stop: m[2] for stop, m in made.items() if m[2]},
    )


def chosen(
    made: Sequence[trawl_board.Winner | trawl_board.Refused],
) -> trawl_board.Winner | trawl_board.Refused:
    """A stop's FAULT first, so one stop unread never lets another be crowned and a fault is
    never hidden (pattern 10); else the surface that won, the likeliest beyond luck (`chance`:
    higher is likelier; its rule names the stop); else the setting's own exit's refusal."""
    refused = [m for m in made if isinstance(m, trawl_board.Refused)]
    if fault := next((m for m in refused if m.reason.startswith(FAULT)), None):
        return fault
    won = [m for m in made if isinstance(m, trawl_board.Winner)]
    return max(won, key=lambda w: w.chance) if won else refused[0]


def surface(
    row: str,
    spec: Spec,
    line: Line,
    todo: Sequence[Cell],
    stop: str,
    read: Callable[[], trawl_board.Outcomes],
    family: int,
    judging: Judging,
) -> tuple[trawl_board.Winner | trawl_board.Refused, int, Mapping[Setting, Verdict]]:
    """One stop's surface of a row on a line, its cells that failed or never ran, and its whole
    surface (empty when it has none). Refused in words: a surface short of a setting. A surface
    whose judging raises (its journal or bars refused or locked, bars changed under a kept cell,
    too few to fold) is a FAULT row naming the error, counted apart, never a refusal and never
    the end of the board (pattern 20)."""
    on, (judge, walk, rerun, _) = f"{line.symbol}.{line.venue}", judging
    try:
        laid = trawl_board.laid(lambda _: read(), {line: todo}, {row: spec}, judge)
        tried = laid.tried.get((f"{row}|{stop}" if stop else row, on), {})
        if short := len(todo) - len(tried):
            said = f"{short} of {len(todo)} settings failed or never ran: no whole surface"
            return trawl_board.Refused(on, row, said), len(laid.failed), {}
        grid = tuple(spec.ranges.values())
        return trawl_board.judge(row, grid, tried, family, walk, rerun), 0, tried
    except JUDGING_FAULTS as why:  #: a line's fault: a named row, counted apart
        return trawl_board.Refused(on, row, f"{FAULT}{type(why).__name__}: {why}"), 0, {}


def generic(
    row: str,
    spec: Spec,
    by_stop: Mapping[str, trawl_board.Pool],
    family: int,
    pooling: Pooling,
    refusal: str | None,
) -> trawl_board.Winner | trawl_board.Refused:
    """A ranged row's one generic row: each stop's lines' whole surfaces pooled and judged
    (`trawl_board.Pool`), the walk and the engine's second run over those lines pooled, and
    the stop that won is the row's (`chosen`). Refused in words: a rule the first rung cannot
    judge (its `refusal`, the reason no surface was laid), under two lines with a whole surface;
    a fault in the pooled judging is named."""
    if refusal is not None:
        said = f"{CANNOT_JUDGE}{refusal}"
        return trawl_board.Refused(trawl_board.ALL, row, said, trawl_board.GENERIC)
    return chosen(
        [generic_stop(row, spec, pool, family, pooling) for pool in by_stop.values()]
        or [generic_stop(row, spec, None, family, pooling)]
    )


def generic_stop(
    row: str,
    spec: Spec,
    pool: trawl_board.Pool | None,
    family: int,
    pooling: Pooling,
) -> trawl_board.Winner | trawl_board.Refused:
    """One stop's pooled surface of a ranged row: refused under two lines, a fault named."""
    held = pool.lines if pool else []
    if len(held) < trawl_board.LEAST_LINES or pool is None:
        said = f"under {trawl_board.LEAST_LINES} lines with a whole surface: {len(held)}"
        return trawl_board.Refused(trawl_board.ALL, row, said, trawl_board.GENERIC)
    try:
        _, rerun = pooling(held)
        return trawl_board.generic_pooled(row, tuple(spec.ranges.values()), pool, family, rerun)
    except JUDGING_FAULTS as why:
        said = f"{FAULT}{type(why).__name__}: {why}"
        return trawl_board.Refused(trawl_board.ALL, row, said, trawl_board.GENERIC)


def keep(
    pools: dict[str, trawl_board.Pool],
    line: Line,
    tried: Mapping[str, Mapping[Setting, Verdict]],
    again: Callable[[str], trawl_board.Again],
) -> None:
    """A line's whole surfaces pooled into the row's stops, then let go by the caller: only
    the journal's place is kept (`reread`)."""
    for stop, surface in tried.items():
        pools.setdefault(stop, trawl_board.Pool(again(stop))).add(line, surface)


def reread(
    row: str,
    spec: Spec,
    cells: Mapping[Line, Sequence[Cell]],
    journal: Callable[[Line], Path],
    judge: trawl_board.Judge,
    stop: str,
) -> trawl_board.Again:
    """A line's verdicts at some settings of a row's stop, read back from its journal and judged
    again: the line's results are never held beside the pool (`trawl_board.Pool`)."""
    base = {v.setting: v.spec.name for v in variants.variants(spec)}
    name = {s: f"{n}|{stop}" if stop else n for s, n in base.items()}

    def again(line: Line, settings: Collection[Setting]) -> Mapping[Setting, Verdict]:
        wanted = {name[s] for s in settings}
        todo = [c for c in cells[line] if c.strategy in wanted]
        last = trawl_board.outcomes(journal(line))
        laid = trawl_board.laid(lambda _: last, {line: todo}, {row: spec}, judge)
        return laid.tried[(f"{row}|{stop}" if stop else row, named(line))]

    return again


def _one_by_one(lines: Collection[Line], judged: Callable[[Line], rung.Verdict]) -> rung.Verdict:
    """One cell run again on each line, pooled as `trawl_board.Pool` pools, its trades let go:
    one line's trades held at a time, never every line's (each line judged twice, its spread)."""
    pool = trawl_board.Pool(lambda line, _: {(): judged(line)})
    for line in lines:
        pool.add(line, {(): judged(line)})
    return pool.pooled()[()]


def judging(read: Callable[[Line], Sequence[Bar]], rates: rung.Rates) -> Judging:
    """The desk's judging of a kept cell on the bars read for its line (the workers' own door,
    `sweep.reader`), at the desk's one capital: the first rung after costs, which refuses a
    record those bars did not make, the ladder's folds, and the engine run again on the cell."""
    settings = Settings(CAPITAL)

    def first(record: Record) -> rung.Verdict:
        return rung.judge(record, read(record.key.cell.line), settings, rates)

    def walk(verdict: rung.Verdict) -> folds.Folded:
        made = verdict.key.cell
        return folds.judge(made, read(made.line), settings, rates, folds.YEARS)

    def rerun(verdict: rung.Verdict) -> rung.Verdict:
        return first(replay(verdict.key.cell, read(verdict.key.cell.line)))

    def pooling(lines: Sequence[Line]) -> tuple[trawl_board.Walk, trawl_board.Rerun]:
        """The same two for a rule's lines pooled (`basket.pool`): each fold of every line
        pooled by its place, in-sample and out-of-sample apart, and the engine run again on
        every line, never one line's bars."""

        def cells(made: Cell) -> list[Cell]:
            return [Cell(made.strategy, line, made.start, made.end, span=DAILY) for line in lines]

        def pooled_walk(verdict: rung.Verdict) -> folds.Walked[rung.Verdict]:
            walked = [
                folds.judge(c, read(c.line), settings, rates, folds.YEARS)
                for c in cells(verdict.key.cell)
            ]
            return folds.Walked(
                tuple(
                    folds.Fold(
                        basket.pool([w.folds[n].inside for w in walked]),
                        basket.pool([w.folds[n].outside for w in walked]),
                    )
                    for n in range(folds.YEARS)
                )
            )

        def pooled_rerun(verdict: rung.Verdict) -> rung.Verdict:
            made = {c.line: c for c in cells(verdict.key.cell)}
            return _one_by_one(made, lambda n: first(replay(made[n], read(n))))

        return pooled_walk, pooled_rerun

    return first, walk, rerun, pooling


def lines(data: Path) -> tuple[Line, ...]:
    """The trawl's lines: the rules' declared universe and every line the history database holds
    daily bars for, once each (a setting is judged on all of them together, his 12 Dec)."""
    read = sweep.reader(data / bars.LIVE)  #: the workers' own door, to the window's end
    held = [line for line in history_bars.lines(data, (*UNIVERSE, *WATCHLIST)) if opens(read, line)]
    return tuple(dict.fromkeys((*SpecRule.declared.universe, *held)))


def opens(read: Callable[[Line], Sequence[Bar]], line: Line) -> bool:
    """Whether a cell over the window finds a bar in it: a line listed after the window's end
    (3ANT, 3 Dec) holds bars, and every cell of it would fail 'no bars in the window'."""
    return any(PASS_WINDOW[0] <= bar.day <= PASS_WINDOW[1] for bar in read(line))


def judged_lines(
    held: Sequence[Line], asked: Collection[str], cells: Mapping[Line, tuple[Cell, ...]], kept: Path
) -> dict[Line, tuple[Cell, ...]]:
    """The lines the board judges: every one this pass or an earlier took (`asked`) and every
    one with a journal in kept, so a rule proved after its lines were run is judged from them
    with no new run. A journal short of its cells is each row's named refusal (`surface`)."""
    return {
        line: cells[line]
        for line in held
        if named(line) in asked or sweep.journal(kept, line).exists()
    }


def named(line: Line) -> str:
    """A line as the asked-file and the board name it."""
    return f"{line.symbol}.{line.venue}"


def share(
    held: Sequence[Line], asked: Mapping[str, str], size: int = PASS_LINES
) -> tuple[Line, ...]:
    """The next pass's lines: the oldest-asked first, a line never asked before any, in the
    store's order among equals; so each pass ends and the next takes up the rest."""
    return tuple(sorted(held, key=lambda line: asked.get(named(line), "")))[:size]


def remember(path: Path, asked: Mapping[str, str], taken: Sequence[Line], now: datetime) -> None:
    """The lines a pass finished marked asked at `now`, beside those before: a pass stopped is
    asked again from the same lines, and the cells it kept are never run twice (`batch.run`)."""
    stamp = now.isoformat()
    kept = {**asked, **{named(line): stamp for line in taken}}
    path.write_text(json.dumps(kept, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def read_asked(path: Path) -> dict[str, str]:
    """The lines asked so far and when; none before the first pass."""
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")  # bounded: one entry a held line
    asked: dict[str, str] = json.loads(text)
    return asked


def main(argv: Sequence[str]) -> None:
    """One pass at the preset over the archive's first day to the ladder's end (`ladder.END`:
    the pound's rates reach no further, so a dollar line's trade is priced, and every day's pass
    is the same cells, the same looks), its count and its board written out."""
    parser = argparse.ArgumentParser(description="the trawl's pass")
    parser.add_argument("preset", choices=[p.name.lower() for p in presets.Preset])
    for name in ("store", "kept", "data"):  # absolute: a worker's process starts elsewhere
        parser.add_argument(name, type=lambda folder: Path(folder).resolve())
    args = parser.parse_args(argv)
    register = args.data / TRIALS
    if not register.exists():
        if earlier := [
            h for p in presets.Preset if (h := home(args.kept, p)).exists() and any(h.iterdir())
        ]:
            raise RuntimeError(f"trawl: {register} is missing but {earlier[0]} holds earlier runs")
        trials.start(register)
    now = datetime.now(UTC)
    held = lines(args.data)
    machine, threads = tune.windows(), sweep.workers(now)

    def go(todo: Sequence[Line], each: Callable[[Sequence[Line]], None]) -> tune.Report[Line]:
        return tune.run(todo, each, machine, args.data, threads)

    book, preset = daily_rows(rulebook.specs()), presets.Preset[args.preset.upper()]
    path = args.data / bars.LIVE
    file = args.kept / f"{preset.name.lower()}.asked.json"
    before = read_asked(file)
    left = unjudgeable(book)  #: named before the first trial, never run, never counted
    for row, why in left.items():
        sys.stdout.write(f"left out, the first rung cannot judge it: {row}: {why}\n")
    tell(f"trawl {args.preset}: planning {len(held)} lines")
    whole = plan(book, preset, held, *PASS_WINDOW, left)  #: every held line's trials count
    tell(f"trawl {args.preset}: planned, entering trials")
    taken = share(held, before)
    made = Plan({line: whole.cells[line] for line in taken}, whole.trials)
    sys.stdout.write(f"cells to ask first: {sum(map(len, made.cells.values()))}\n")
    report = run(made, preset, register, path, args.kept, go)
    remember(file, before, taken, now)
    seen = {**before, **dict.fromkeys(map(named, taken), "")}
    mine = home(args.kept, preset)
    done = judged_lines(held, seen, whole.cells, mine)
    died = [f"{line.symbol} on {line.venue}" for line in report.died]
    store = ladder_set_epon.store(args.data)  #: set TRAWL's own view: its rates and its lines
    judged = judging(sweep.reader(path), store.pounds)
    store_lines = {named(line) for line in store.held}
    asked = searching(sweep.reader(path), store.pounds)
    of = stamped(sweep.reader(path), store.pounds)
    said = board(book, done, register, mine, judged, report.died, store_lines, asked, of)
    out = {"preset": args.preset, "lines": len(done), "of": len(held), "died": died, "board": said}
    sys.stdout.write(json.dumps(out) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
