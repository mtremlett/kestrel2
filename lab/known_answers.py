"""known_answers - DO THE BOARD'S RUNGS STILL KNOW A TRUE EDGE ON REAL PRICES? (RB-385)

`python -m lab.known_answers` plants books whose worth is known on the ten funds' real closes and
asks every rung of the board, by the board's own hands, at the luck mark a catalogue rule is
judged at. Each risky fund is held or not in spells of a month: a book peeks at the coming spell
just often enough to earn a known yearly Sharpe after costs, or never peeks and tosses a coin.
`lab.judge_rates` counts made-up markets; this asks on the prices real strategies are judged on.

`SAID_BEFOREHAND` was written on 21 Dec from RB-383's diagnosis, before these seeds were asked. RED:
a rung refuses more true edges than stated, too few of them pass, a book earns something else than
was planted, or a book of no skill passes or reaches a paper trial. No answer is kept, no try
counted and no name left behind, so no planted book can be promoted or given a ticket."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk.lines import TAG, Line
from desk.store import Bar
from lab import history_bars, judge_board, judge_catalogue_tries, judge_strategies, judge_tries
from lab.judge_book import FULL
from lab.judge_final import Silent, Verdict
from lab.judge_holdings import Holdings
from lab.worlds import YEAR

BOOK_NAME = "known answer"  #: the name a planted book is asked under: no strategy's and no rule's
SPELL = 20  #: sessions a fund is held, or not, at a time
FUNDS_HELD = judge_strategies.KINDS - 1  #: the funds a book may hold; the last is cash
BOOK_SHARE = FULL // FUNDS_HELD  #: of the account in each fund held, as a catalogue rule holds it
PEEKS = {  #: a kind of book -> how often it knows the coming spell, as the diagnosis found it
    "edge-1.0": 0.285,
    "edge-1.3": 0.379,
    "edge-1.5": 0.441,
    "no-skill": 0.0,
}
WORTH = {"edge-1.0": 1.0, "edge-1.3": 1.3, "edge-1.5": 1.5}  #: the yearly Sharpe each plants
WORTH_WITHIN = 0.15  #: how far the books' mean Sharpe may stand from what was planted
BOOKS_A_KIND = 20  #: books a kind
SEEDS = range(100, 100 + BOOKS_A_KIND)  #: never the diagnosis's own, 0-9
WORKERS = 3
Job = tuple[str, int]


class Stated(NamedTuple):
    """Of `BOOKS_A_KIND` books, the fewest and most a rung refuses, and that pass them all."""

    refuses: Mapping[str, tuple[int, int]]  #: a rung not named: none to `FEW_REFUSED`
    passes: tuple[int, int]


FEW_REFUSED = 2  #: a rung that refused none of the diagnosis's books may refuse this many
#: Of the diagnosis's 30 books at 1.0, market refused 24, crash 5, luck 2 and 6 passed; of 30 at
#: 1.5 the walk stopped 11 as too good to be true, crash 1, and 19 passed; of 10 at 1.3 crash
#: refused 2 and 8 passed. Each widened by about two spreads. It asked no coin tosses: theirs is
#: from what simply holding the nine funds earned (Sharpe 0.40, luck 1.81, walk 2.32).
SAID_BEFOREHAND = {
    "edge-1.0": Stated({"market": (10, 20), "crash": (0, 8), "luck": (0, 5)}, (0, 9)),
    "edge-1.3": Stated({"crash": (0, 8), "market": (0, 3)}, (11, 20)),
    "edge-1.5": Stated({"walk": (0, 12), "crash": (0, 4)}, (8, 20)),
    "no-skill": Stated(
        dict.fromkeys(("costs", "years", "crash"), (0, 20))
        | dict.fromkeys(("chance", "market"), (18, 20))
        | {"luck": (17, 20), "survival": (17, 20), "walk": (14, 20)},
        (0, 0),
    ),
}


class Prices(NamedTuple):
    """The funds' real closes in whole pence, cash last, and their sessions."""

    closes: NDArray[np.int64]
    days: tuple[date, ...]


class Answer(NamedTuple):
    """What the board said of one planted book, every rung that refused it, and its own Sharpe."""

    verdict: Verdict
    refused: tuple[str, ...]
    asked: tuple[str, ...]
    sharpe: float


def prices(door: Callable[[Line], Sequence[Bar]], funds: Sequence[Line]) -> Prices:
    """The funds' closes with their dividends in, from the last fund's first day, as the board
    reads them; a fund lacking a session is refused by the board's own reader."""
    lines = [replace(fund, symbol=fund.symbol + TAG) for fund in funds]
    read = {line.symbol: list(door(line)) for line in lines}
    start = max(bars[0].day for bars in read.values())
    whole = {symbol: [b for b in bars if b.day >= start] for symbol, bars in read.items()}
    return Prices(judge_board._whole(whole, lines), tuple(b.day for b in whole[lines[0].symbol]))


def planted(closes: NDArray[np.int64], peek: float, seed: int) -> NDArray[np.int64]:
    """One book's decisions: each risky fund's own spells, each held when the fund beats cash over
    the days the book will hold it for if the book peeks at it (a chance of `peek`), else on the
    toss of a coin. The book holds a decision from the next close; a day more moves no older one."""
    moves = np.log(closes[1:] / closes[:-1])
    over = moves - moves[:, -1:]
    out, sessions = np.zeros(closes.shape, dtype=np.int64), len(closes)
    for fund in range(FUNDS_HELD):
        rng = np.random.default_rng((seed, fund))
        for start in range(-int(rng.integers(SPELL)), sessions, SPELL):
            first, end = max(start, 0), min(start + SPELL, sessions)
            rises = over[first + 1 : end + 1, fund].sum() > 0
            peeks, heads = rng.random() < peek, rng.random() < 0.5
            out[first:end, fund] = BOOK_SHARE * int(rises if peeks else heads)
    return out


def mark() -> float:
    """The luck mark a catalogue rule is judged at now, by every real rule tried, none of these."""
    return judge_tries.mark(judge_tries.count(judge_catalogue_tries.tried()))


def ask(on: Prices, luck: float, job: Job) -> Answer:
    """Every rung of the board asked of one planted book, joined by the board's own hands, with
    nothing handed a folder to keep it in; the book's name is taken away again whatever happens."""
    kind, seed = job
    judge_board._ladder_whole()
    judge_strategies.register(BOOK_NAME, on.closes, planted(on.closes, PEEKS[kind], seed))
    try:
        up = judge_board._marked(judge_board.BOARD_RUNGS, luck)
        rung = partial(judge_board._asked, closes=on.closes, days=on.days)
        kept = judge_board.extend({}, up, rung, judge_board.FILED, names=(BOOK_NAME,))
        if BOOK_NAME not in kept:
            raise judge_board.Hung(f"{kind} {seed}: not answered in {judge_board.HUNG_AFTER:g}s")
        got = judge_board.answered(BOOK_NAME, up, kept[BOOK_NAME], on.closes)
        gains = Holdings(BOOK_NAME, on.closes, on.days).own_book()[0].returns
    finally:
        judge_strategies.REGISTERED.pop(BOOK_NAME, None)
    if got.final is None:
        raise Silent(f"no answer from {', '.join(got.to_come)}")
    refused = tuple(name for name, said in got.said.items() if not said.passed)
    sharpe = float(gains.mean() / gains.std() * YEAR**0.5)
    return Answer(got.final.verdict, refused, tuple(got.said), sharpe)


Answers = dict[str, tuple[Answer, ...]]
Mapper = Callable[[Callable[[Job], Answer], list[Job]], Iterable[Answer]]


def answers(on: Prices, luck: float, seeds: range = SEEDS, mapper: Mapper = map) -> Answers:
    """Every kind of book asked on every seed."""
    jobs = [(kind, seed) for kind in PEEKS for seed in seeds]
    got = list(mapper(partial(ask, on, luck), jobs))
    return {
        kind: tuple(a for (k, _), a in zip(jobs, got, strict=True) if k == kind) for kind in PEEKS
    }


def _band(kind: str, rung: str) -> tuple[int, int]:
    return SAID_BEFOREHAND[kind].refuses.get(rung, (0, FEW_REFUSED))


def _edge_faults(kind: str, got: Sequence[Answer]) -> Iterator[str]:
    """What is wrong with the answers to books that have a true edge."""
    for rung in got[0].asked:
        no, most = sum(rung in a.refused for a in got), _band(kind, rung)[1]
        if no > most:
            yield f"{rung} refuses true edges: {no} of {len(got)} {kind} books, at most {most}"
    passed, least = sum(a.verdict is Verdict.PASSED for a in got), SAID_BEFOREHAND[kind].passes[0]
    if passed < least:
        yield f"only {passed} of {len(got)} {kind} books pass, at least {least}"
    earned = float(np.mean([a.sharpe for a in got]))
    if not abs(earned - WORTH[kind]) <= WORTH_WITHIN:
        yield f"{kind} books earn a yearly Sharpe of {earned:.2f}: the book or the prices moved"


def faults(got: Answers) -> tuple[str, ...]:
    """Every reason for RED; none is green. A kind not asked `BOOKS_A_KIND` times is one."""
    out = []
    for kind in PEEKS:
        books = got.get(kind, ())
        if len(books) != BOOKS_A_KIND:
            out.append(f"{kind}: {len(books)} books asked, not {BOOKS_A_KIND}")
        elif kind in WORTH:
            out += _edge_faults(kind, books)
        elif through := [a for a in books if a.verdict is not Verdict.REFUSED]:
            out.append(f"{len(through)} of {len(books)} books of no skill were let through")
    return tuple(out)


def _told(no: int, band: tuple[int, int]) -> str:
    said = "" if band[0] <= no <= band[1] else ", NOT AS STATED"
    return f"{no} ({band[0]}-{band[1]}{said})"


def tell(got: Answers) -> Iterator[str]:
    """A plain line a rung, then a kind: what happened beside what was stated; then the verdict."""
    yield f"Books refused of {BOOKS_A_KIND} a kind (what was stated beforehand):"
    for rung in next(iter(got.values()))[0].asked:
        no = {kind: sum(rung in a.refused for a in books) for kind, books in got.items()}
        yield f"{rung}: " + ", ".join(f"{k} {_told(n, _band(k, rung))}" for k, n in no.items())
    for kind, books in got.items():
        said = [a.verdict for a in books]
        yield (
            f"{kind} books: yearly Sharpe {np.mean([a.sharpe for a in books]):.2f}; "
            f"passed {_told(said.count(Verdict.PASSED), SAID_BEFOREHAND[kind].passes)}, "
            f"paper trial {said.count(Verdict.PAPER_TRIAL)}, "
            f"refused {said.count(Verdict.REFUSED)}"
        )
    why = faults(got)
    yield f"RED: {'; '.join(why)}" if why else "GREEN: every rung still knows a true edge"


def quiet() -> None:
    """A worker's start: below normal priority, so the desk's own work goes first."""
    if sys.platform == "win32":
        import ctypes
        from subprocess import BELOW_NORMAL_PRIORITY_CLASS

        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        here = ctypes.c_void_p(kernel.GetCurrentProcess())
        if not kernel.SetPriorityClass(here, BELOW_NORMAL_PRIORITY_CLASS):
            raise ctypes.WinError()


def main(argv: list[str]) -> int:
    """The whole check on `WORKERS` quiet processes; exits 1 when it is red."""
    if argv:
        raise SystemExit(f"python -m lab.known_answers takes nothing, not {' '.join(argv)}")
    on = prices(history_bars.reader(Path(os.environ["KESTREL2_DATA"])), judge_board.funds())
    with ProcessPoolExecutor(WORKERS, get_context("spawn"), initializer=quiet) as pool:
        got = answers(on, mark(), mapper=lambda one, jobs: pool.map(one, jobs))
    sys.stdout.write("\n".join(tell(got)) + "\n")
    return 1 if faults(got) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
