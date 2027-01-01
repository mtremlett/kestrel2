"""judge_power - THE POWER TABLE THE LADDER'S MARKS ARE SET FROM: how often a planted book of 20
years reaches PAPER and real money, by the board's own path, at today's marks and at candidates
named here before any run. No real strategy is read, and no mark is moved.
`python -m lab.judge_power <first> <past> <out>` asks a shard of seeds, on GitHub, never his PC;
`python -m lab.judge_power <folder>` joins the shards, keeps the table once and tells it."""

from __future__ import annotations

import json
import math
import os
import sys
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import astuple, dataclass
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from lab import judge_board, judge_book, judge_counted, judge_final, judge_rates, judge_rung_market
from lab.judge_final import Verdict
from lab.judge_holdings import Holdings
from lab.judge_planted import FIRST_CLOSE, HELD, PERIOD
from lab.worlds import SWING, YEAR

KEPT, YEARS, PER_ROW = Path("judge", "power.jsonl"), 20, 200
SEED_BLOCKS = (2000, 2200)  #: first seeds: the marks are set on one block, then proven on the other
PREMIUM = 0.5  #: the yearly Sharpe the market pays over cash, as US shares did in 20 years
EDGES = (0.0, 0.2, 0.4, 0.7, 1.0)  #: yearly Sharpe left after costs and the market's own share
POWER_ROWS = {"fake": (0.0, 0.0), "rider": None, **{f"edge-{e:g}": (e, PREMIUM) for e in EDGES}}
Books = dict[str, list["Asked"]]


@dataclass(frozen=True)
class Asked:
    """One book's answer, whether the paper door opens but for beating its own lines held, and what
    the marks are put to: luck's figure and the market rung's errors (None: unread, or too good)."""

    verdict: str
    refused: tuple[str, ...]
    door: bool
    luck: float | None
    left: float | None


@dataclass(frozen=True)
class Marks:
    """A candidate: whether paper asks a book to beat its own lines held, and the fewest errors
    asked of luck and of what the market leaves (None: not asked)."""

    beats: bool
    luck: float | None
    left: float | None


TODAY = Marks(True, None, None)
LUCK_FLOORS = (None, 1.0, 1.5, 2.0, 2.25, 2.5, 2.75, 3.0, 3.25)
LEFT_FLOORS = (None, 0.0, 0.5, 1.0, 1.5, 1.75, 2.0, 2.5)
CANDIDATES = [Marks(b, k, f) for b in (True, False) for k in LUCK_FLOORS for f in LEFT_FLOORS]


def planted(kind: str, seed: int) -> tuple[NDArray[np.int64], tuple[date, ...]]:
    """One row's book on one seed as the board is handed it: the market held whole one half of the
    days, its held days paid the edge, its costs and its planted fall; or, a rider, every day."""
    if (row := POWER_ROWS[kind]) is None:
        ride = judge_final.riding(seed, YEARS)
        return judge_rates.handed(ride.closes, ride.weights, seed, False)
    (edge, premium), costs = row, judge_book.Costs()
    days = np.arange(YEARS * YEAR)
    held = days % PERIOD < HELD
    paid = 4 / PERIOD * (costs.commission_bp + costs.half_spread_bp) / judge_book.FULL
    paid -= math.log1p(-judge_final.CRASH_FALL) / len(days)
    timed = edge * SWING / YEAR**0.5 + paid  #: up on a held night, down on any other
    moves = SWING * np.random.default_rng(seed).standard_normal(len(days))
    moves += premium * SWING / YEAR**0.5 - SWING**2 / 2 + np.where(np.roll(held, 1), timed, -timed)
    closes = np.rint(FIRST_CLOSE * np.exp(np.cumsum(moves))).astype(np.int64)[:, None]
    weights = np.where(held, judge_book.TAKEN, 0).astype(np.int64)[:, None]
    return judge_rates.handed(closes, weights, seed, True)


def one(job: tuple[str, int]) -> Asked:
    """The board's whole answer for one book; a rung still to come is a fault."""
    closes, days = planted(*job)
    got = judge_board.asked_whole(judge_rates.ON_BOARD, closes, days)
    if got.final is None or got.to_come:
        raise judge_final.Silent(f"no answer from {', '.join(got.to_come)}")
    paid = got.said[judge_final.PAID]._replace(figure=1.0, mark=0.0)  #: as if it beat its lines
    door = judge_final.final(got.said, {**got.said, judge_final.PAID: paid}).verdict
    left = judge_rung_market.left(Holdings(judge_rates.ON_BOARD, closes, days))
    luck = got.said[judge_final.LUCK].figure
    said = got.final.verdict.name, got.final.refused, door in judge_final.OPENS
    return Asked(*said, luck, None if left is None else left[0])


def reaches(got: Asked, marks: Marks) -> tuple[bool, bool]:
    """Whether a book reaches paper or better, and real money, at a candidate's marks: real money
    is today's pass and the candidate's floors too, so never looser than today."""
    asked = ((marks.luck, got.luck), (marks.left, got.left))
    over = all(m is None or (f is not None and f >= m) for m, f in asked)
    opens = got.verdict in [v.name for v in judge_final.OPENS] or (got.door and not marks.beats)
    return over and opens, over and got.verdict == Verdict.PASSED.name


def counts(books: Books, marks: Marks) -> dict[str, tuple[int, int]]:
    """Each row's books that reach paper or better, and real money, at one candidate's marks."""
    said = {kind: [reaches(b, marks) for b in got] for kind, got in books.items()}
    return {kind: (sum(p for p, _ in s), sum(r for _, r in s)) for kind, s in said.items()}


def missed(books: Books, marks: Marks) -> list[str]:
    """Each target, fixed 24 Dec 2026 before the table was run, that a candidate misses."""
    got, out = counts(books, marks), []
    for kind, most in (("fake", 0), ("rider", 2)):
        for door, n in zip(("paper", "real"), got[kind], strict=True):
            out += [f"{kind} {door} {n}, at most {most}"] if n > most else []
    short = got["edge-0.4"][0] < PER_ROW // 2
    return out + [f"edge-0.4 paper {got['edge-0.4'][0]}, at least {PER_ROW // 2}"] * short


def tell(books: Books) -> Iterator[str]:
    """The table, a line a candidate: each row's paper and real-money counts, and what it misses."""
    yield "beats its lines, luck, left | paper/real of 200: " + ", ".join(books)
    for marks in CANDIDATES:
        row = ", ".join(f"{p}/{r}" for p, r in counts(books, marks).values())
        yield f"{astuple(marks)} | {row} | {'; '.join(missed(books, marks)) or 'MEETS'}"
    if all(missed(books, marks) for marks in CANDIDATES):
        yield "NO CANDIDATE MEETS THE TARGETS: no mark is set, and no target is moved"


def code() -> str:
    """The code mark of the ladder and of what plants and counts here: one mark, one table."""
    own = (Path(__file__), Path(judge_rates.__file__))
    return judge_counted.digest((*judge_counted.files(), *own))


def books(table: dict[str, Any]) -> Books:
    """A kept table's books, read back."""
    kept_ = table["books"].items()
    return {k: [Asked(x[0], tuple(x[1]), *x[2:]) for x in v] for k, v in kept_}


def join(folder: Path) -> dict[str, Any]:
    """The shards under `folder` as one table; refused unless all are this code's, on 200 seeds."""
    found = folder.rglob("power-*.json")
    got = [json.loads(p.read_text("utf-8")) for p in found]  # bounded: ten seeds a shard
    got.sort(key=lambda s: int(s["first"]))
    if any(s["code"] != code() for s in got):
        raise SystemExit("refused: a shard was asked of other code than this")
    seeds = [n for s in got for n in range(s["first"], s["past"])]
    if not any(seeds == list(range(first, first + PER_ROW)) for first in SEED_BLOCKS):
        raise SystemExit(
            f"refused: not the {PER_ROW} seeds of a block {SEED_BLOCKS}, but {len(seeds)}"
        )
    whole = {k: [b for s in got for b in s["books"][k]] for k in POWER_ROWS}
    return {"code": code(), "first": seeds[0], "books": whole}


def kept(data: Path, first: int = SEED_BLOCKS[0]) -> dict[str, Any] | None:
    """The table kept under this code on one block of seeds, or None."""
    path = data / KEPT
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as rows:
        found = (t for t in map(json.loads, rows) if (t["code"], t["first"]) == (code(), first))
        return next(found, None)


def keep(data: Path, table: dict[str, Any]) -> None:
    """THE ONE WRITER of a table: one a code mark and block, so no second count is shopped for."""
    if kept(data, table["first"]) is not None:
        raise SystemExit("refused: a table of this code is already kept")
    (data / KEPT).parent.mkdir(parents=True, exist_ok=True)
    with (data / KEPT).open("a", encoding="utf-8") as out:
        out.write(json.dumps(table) + "\n")


def main(argv: list[str]) -> None:
    """The shards of a folder joined, kept and told; or one shard asked and written."""
    if len(argv) == 1:
        table = join(Path(argv[0]))
        keep(Path(os.environ["KESTREL2_DATA"]), table)
        sys.stdout.write("\n".join(tell(books(table))) + "\n")
        return
    first, past = int(argv[0]), int(argv[1])
    seeds = range(first, past)
    with ProcessPoolExecutor() as pool:
        got = {k: [astuple(b) for b in pool.map(one, [(k, s) for s in seeds])] for k in POWER_ROWS}
    row = {"code": code(), "first": first, "past": past, "books": got}
    Path(argv[2]).write_text(json.dumps(row), "utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
