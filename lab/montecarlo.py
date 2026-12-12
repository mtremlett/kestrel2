"""montecarlo - THE LADDER'S MONTE CARLO RUNG: how bad could the same trades have run?

A trial's trades, each as its return on the equity it was taken with, are drawn again with
replacement PATHS times, as many to a path as the trial made, and each path is compounded.
What comes back is the spread of the drawdowns and of the returns those paths make. It
measures; no verdict reads it. `judge_book` is its one gate, a rule's BOOK (at most HOLDINGS
lines at once, a free place taken at random among the day's buys) drawn again in blocks to ten
years: PASS while the 95th-percentile worst fall is within `Settings.peak_fall`, else FAIL.
The draw is seeded, so a trial run again is
resampled the same; a faster draw (a GPU) may stand behind `resample` only if it gives the
same answer.

`python -m lab.montecarlo` resamples every cell the ladder judged (its results file) and every
cell the grid holds, and keeps one record per cell under `montecarlo/` in the data folder,
keyed by what made it: a cell whose inputs have not changed is kept, not resampled again.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any, BinaryIO

import numpy as np

from desk.bars import LIVE
from desk.command import CAPITAL
from desk.lines import LINES, Line
from desk.orders import HOLDINGS, Settings
from lab import batch, cell, history_bars, ladder, ladder_parts, rung, rung_ci, sweep
from lab.cell import Cell, Record, Trade
from lab.reproduce import Reproduction

ME = "lab.montecarlo"  #: this module as the cell knows it
FOLDER, RESULTS = "montecarlo", "results.jsonl"
PATHS = 1000
QUANTILES = (Decimal("0.05"), Decimal("0.5"), Decimal("0.95"))  #: the cuts reported


@dataclass(frozen=True)
class Spread:
    """A measure's value at each cut of QUANTILES, lowest cut first."""

    low: Decimal
    median: Decimal
    high: Decimal


@dataclass(frozen=True)
class Resampled:
    """The drawdowns (a fraction of the peak, never negative) and the total returns of the paths."""

    paths: int
    drawdown: Spread
    returns: Spread


def resample(trades: Sequence[Decimal], seed: int, paths: int = PATHS) -> Resampled:
    """The spread of drawdowns and returns over `paths` resamplings of the trades' returns."""
    if not trades:
        raise ValueError("montecarlo: no trades to resample")
    if paths < 1:
        raise ValueError(f"montecarlo: paths must be at least 1, got {paths}")
    if any(t <= -1 for t in trades):
        raise ValueError("montecarlo: a trade's return of -100% or worse leaves no equity")
    rng = random.Random(seed)  # noqa: S311 - a repeatable draw, not a secret
    drawdowns: list[Decimal] = []
    returns: list[Decimal] = []
    for _ in range(paths):
        drawdown, total = _path(rng.choices(trades, k=len(trades)))
        drawdowns.append(drawdown)
        returns.append(total)
    return Resampled(paths, _spread(drawdowns), _spread(returns))


def _path(drawn: Sequence[Decimal]) -> tuple[Decimal, Decimal]:
    """The deepest fall from a peak, and the total return, of one compounded path."""
    equity = peak = Decimal(1)
    deepest = Decimal(0)
    for t in drawn:
        equity *= 1 + t
        peak = max(peak, equity)
        deepest = max(deepest, 1 - equity / peak)
    return deepest, equity - 1


def _spread(values: list[Decimal]) -> Spread:
    ordered = sorted(values)
    low, median, high = (ordered[int(q * (len(ordered) - 1))] for q in QUANTILES)
    return Spread(low, median, high)


YEARS, SESSIONS = 10, 252  #: a drawn history is ten years of sessions, whatever the record's length
BOOKS = 10  #: the books drawn from a record; the PATHS paths are shared among them


@dataclass(frozen=True)
class Held:
    """A trade a line held: the session it was bought on (an index) and each day's gain, a part
    of the line's own part (`lab/basket.py`'s days), the first day's from the buy's fill."""

    start: int
    days: tuple[float, ...]


def _book(
    trades: Sequence[Held], length: int, places: int, rng: np.random.Generator
) -> list[float]:
    """One book's days, each a part of the account: at most `places` trades at once, each a
    `places`th of it, a free place taken at random among the day's buys."""
    buys: dict[int, list[Held]] = {}
    for trade in trades:
        buys.setdefault(trade.start, []).append(trade)
    held: list[int] = []  #: the sessions the trades in hand end on
    book = [0.0] * length
    for day in range(length):
        held = [end for end in held if end > day]
        today = buys.get(day, [])
        for pick in rng.choice(len(today), min(len(today), places - len(held)), replace=False):
            trade = today[pick]
            held.append(day + len(trade.days))
            for at, gain in enumerate(trade.days[: length - day]):
                book[day + at] += gain / places
    return book


def worst_fall(
    trades: Sequence[Held], length: int, name: str, places: int = HOLDINGS, paths: int = PATHS
) -> float:
    """The 95th-percentile worst fall of `paths` ten-year histories, drawn in blocks of
    `rung_ci.BLOCK` days from BOOKS books of the record's `length` sessions, seeded by the rule's
    `name`: the same name and trades, the same fall."""
    seed = int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)
    draw = np.random.default_rng(seed)
    size = YEARS * SESSIONS
    blocks, each = -(-size // rung_ci.BLOCK), -(-paths // BOOKS)
    falls: list[float] = []
    for _ in range(BOOKS):
        book = np.array(_book(trades, length, places, draw))
        starts = draw.integers(0, length, (each, blocks, 1))
        days = book[(starts + np.arange(rung_ci.BLOCK)) % length].reshape(each, -1)[:, :size]
        value = np.cumprod(1 + days, axis=1)
        high = np.maximum.accumulate(np.maximum(value, 1), axis=1)
        falls.extend((1 - value / high).max(axis=1))
    return float(np.quantile(falls, 0.95))


def judge_book(
    trades: Sequence[Held], length: int, name: str, places: int = HOLDINGS
) -> tuple[rung.Answer, str]:
    """The rung's answer: PASS when the book's worst fall is within the account's limit, FAIL
    above, THIN on a record too short for `rung_ci.BLOCKS` blocks or with no trade."""
    if not trades or length < rung_ci.BLOCKS * rung_ci.BLOCK:
        return rung.Answer.THIN, f"{len(trades)} trades over {length} sessions: too few to draw"
    fall, limit = worst_fall(trades, length, name, places), float(Settings(CAPITAL).peak_fall)
    why = f"worst fall {fall:.1%} (95th of {PATHS} {YEARS}-year paths), books of {places} places"
    return (rung.Answer.PASS if fall <= limit else rung.Answer.FAIL), f"{why}, limit {limit:.0%}"


@dataclass(frozen=True)
class Job:
    """A cell to resample: where it came from, what made its trades, and the trades if held."""

    source: str  #: "ladder" or "grid"
    cell: Cell
    made: str  #: the key the source gave it: change that and the cell is resampled again
    trades: tuple[Trade, ...] | None  #: the grid's held trades; None for the ladder's own


#: a job's trades, each as its return after costs; or, as words, the desk's sizing refusing them
Gains = Callable[[Job], Sequence[Decimal] | str]


def _lines(path: Path) -> Iterator[dict[str, Any]]:
    """The whole lines of a results file, a last line cut short by a stop left out."""
    if not path.exists():
        return
    with path.open("rb") as stream:
        for line in stream:
            if line.endswith(b"\n"):
                yield json.loads(line)


def _whole(path: Path) -> int:
    """The length of a results file up to its last newline, found from the end, unread whole."""
    with path.open("rb") as stream:
        end = stream.seek(0, os.SEEK_END)
        while end > 0:
            start = max(0, end - 65536)
            stream.seek(start)
            cut = stream.read(end - start).rfind(b"\n")
            if cut >= 0:
                return start + cut + 1
            end = start
    return 0


def _cell(lines: Mapping[tuple[str, str], Line], row: Mapping[str, Any], start: str) -> Cell:
    """The cell a results line names, over the window from `start` to the line's own end."""
    strategy, symbol, venue, _, end = row["cell"]
    line = lines[symbol, venue]
    return Cell(strategy, line, date.fromisoformat(start), date.fromisoformat(end))


def jobs(
    home: Path, kept: Mapping[tuple[str, ...], str] | None = None
) -> Iterator[tuple[list[Job], int]]:
    """Every ladder cell that traded and every grid cell held, the latest line of each, a batch
    per file (the ladder's results, then each grid journal: a cell's lines are all in its line's
    journal), each with the count of its error rows passed over (a failed cell holds no trades).
    Only one journal's trades are held at a time, never every cell's (rungs-montecarlo-flat).

    A grid row whose resampling is in `kept` (same id and key) has its trades left unparsed
    (None): `run` counts it kept and never asks for its gains.
    """
    kept = kept or {}
    stored = sweep.held(
        home / "grid" / "store"
    )  #: the grid's lines; the desk's own take precedence
    lines = {(x.symbol, x.venue): x for x in (*stored, *LINES)}
    found: dict[tuple[str, ...], Job] = {}
    for row in _lines(home / ladder.FOLDER / ladder.RESULTS):
        if row.get("trades") and "key" in row:
            found[("ladder", *row["cell"])] = Job(
                "ladder", _cell(lines, row, row["from"]), row["key"], None
            )
    yield list(found.values()), 0
    for path in sorted((home / "grid" / "held").glob("*/*.jsonl")):
        latest: dict[tuple[str, ...], dict[str, Any]] = {}
        errors = 0
        for row in _lines(path):
            if "error" in row:
                errors += 1
                continue
            latest[tuple(row["cell"])] = row
        yield [job for row in latest.values() for job in _held(lines, row, kept)], errors


def _held(
    lines: Mapping[tuple[str, str], Line],
    row: Mapping[str, Any],
    kept: Mapping[tuple[str, ...], str],
) -> list[Job]:
    """The job of one grid row, its trades parsed only if not kept; none if it held no trades."""
    made = row["code"] + row["data"]
    held = None if kept.get(("grid", *row["cell"])) == _key(made) else row["trades"]
    trades = None
    if held is not None:
        trades = tuple(Trade(date.fromisoformat(b), s and date.fromisoformat(s)) for b, s in held)
    job = Job("grid", _cell(lines, row, row["cell"][3]), made, trades)
    return [job] if job.trades is None or job.trades else []


def _key(made: str) -> str:
    """What made the resampling: its source's key and the code of this rung and all it reaches."""
    return hashlib.sha256(f"{made}\n{cell.RUNGS[ME]}\n{PATHS}".encode()).hexdigest()


def run(home: Path, gains: Gains) -> str:
    """Every job resampled and kept under home, a job kept already skipped: the line of counts."""
    results = home / FOLDER / RESULTS
    results.parent.mkdir(parents=True, exist_ok=True)
    kept = {tuple(row["id"]): row["key"] for row in _lines(results)}
    tally = {"now": 0, "before": 0, "refused": 0, "failed": 0}
    size = results.exists() and results.stat().st_size
    errors = 0
    with results.open("ab") as out:
        out.truncate(_whole(results) if size else 0)
        for found, passed in jobs(home, kept):
            errors += passed
            for job in found:
                _one(out, job, kept, gains, tally)
    done = f"{tally['now']} resampled now, {tally['before']} kept from before"
    done += f", {tally['refused']} refused by the desk's sizing" if tally["refused"] else ""
    done += f", {tally['failed']} could not be resampled" if tally["failed"] else ""
    return done + (f", {errors} grid error row{'s' * (errors != 1)} passed over" if errors else "")


def _one(
    out: BinaryIO,
    job: Job,
    kept: Mapping[tuple[str, ...], str],
    gains: Gains,
    tally: dict[str, int],
) -> None:
    """One job resampled and kept, or counted kept, refused or failed; a stop names the job."""
    id_, key = [job.source, *batch.row(job.cell)], _key(job.made)
    if kept.get(tuple(id_)) == key:
        tally["before"] += 1
        return
    try:
        made = gains(job)
        if isinstance(made, str):  #: the desk's sizing declined: a fact of the cell
            _keep(out, {"id": id_, "key": key, "refused": made})
            tally["refused"] += 1
            return
        got = resample(made, int(key[:16], 16))
    except ladder.FAILED as error:
        sys.stderr.write(f"montecarlo: {id_}: {error}\n")
        tally["failed"] += 1
        return
    except BaseException as stop:  #: re-raised, never swallowed: it names the job it stopped on
        stop.add_note(f"montecarlo: stopped on {' '.join(id_[:4])}")
        raise
    row = {"id": id_, "key": key, "trades": len(made), "paths": got.paths}
    _keep(out, row | {"drawdown": _out(got.drawdown), "returns": _out(got.returns)})
    tally["now"] += 1


def _keep(out: BinaryIO, row: dict[str, Any]) -> None:
    """One result line, written whole and forced to disk."""
    out.write(json.dumps(row).encode() + b"\n")
    out.flush()
    os.fsync(out.fileno())


def _out(spread: Spread) -> list[str]:
    """A spread as the results file keeps it: each cut as exact decimal text, lowest cut first."""
    return [str(spread.low), str(spread.median), str(spread.high)]


def priced(home: Path) -> Gains:
    """The gains of a job from its line's bars and the pound, both from the history database (the
    one door for prices); a grid job's bars as the grid reads them there (`batch.stored`). A line
    the database lacks is its cell's named fault, never a stop of the pass. A rule judged behind
    its authors' figures is judged behind its reproductions, made once from the ladder's door."""
    pounds = cache(lambda: history_bars.pounds(home))
    behind: dict[str, tuple[Reproduction, ...]] = {}
    settings = Settings(CAPITAL)
    stores = {"ladder": history_bars.reader(home), "grid": batch.stored(home / LIVE)}

    def gains(job: Job) -> Sequence[Decimal] | str:
        read = stores[job.source]
        try:
            bars = read(job.cell.line)
        except LookupError as missing:  #: a line the database lacks: this cell's fault (O95 I14)
            raise ValueError(f"{job.cell}: {missing}") from missing
        if job.trades is None:
            record = cell.run(job.cell, bars)
        else:
            now = cell.key(job.cell, bars)
            if now.code + now.data != job.made:
                raise ValueError(f"{job.cell}: the held trades were not made by this code and bars")
            record = Record(now, len(bars), job.trades)
        made = ladder_parts._made(job.cell.strategy, behind, stores["ladder"])
        judged = rung.judge(record, bars, settings, pounds(), made)
        return judged.refusal if judged.refusal is not None else [p.gain for p in judged.trades]

    return gains


def main(env: Mapping[str, str]) -> int:
    """Resample the data folder named by KESTREL2_DATA and print the line of counts."""
    if not env.get("KESTREL2_DATA"):
        sys.exit("montecarlo: KESTREL2_DATA names no data folder, so there is nothing to resample")
    home = Path(env["KESTREL2_DATA"])
    sys.stdout.write(run(home, priced(home)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ))
