"""known_answers - DO THE BOARD'S RUNGS STILL KNOW A TRUE EDGE ON REAL PRICES? (RB-385)

`python -m lab.known_answers` plants books whose worth is known on the ten funds' real closes and
asks every rung of the board, by the board's own hands, at the luck mark a catalogue rule is
judged at. Each risky fund is held or not in spells of a month: a book peeks at the coming spell
just often enough to earn a known yearly Sharpe after costs, or never peeks and tosses a coin.
`lab.judge_rates` counts made-up markets; this asks on the prices real strategies are judged on.

`SAID_BEFOREHAND` was written on 21 Dec before these seeds were asked, but for two (28 Dec). RED:
a rung refuses more or fewer books of any kind than stated, more or fewer true edges pass, a book
earns something else than was planted, or a book of no skill passes or reaches a paper trial; or a
paper ticket's prices are not those of the last finished session (`stale`; the books' own end where
the board's are frozen). Only
the run's day, ladder and faults are kept (`KEPT_RUNS`, read by `lab.answers_watch`): no book's
answer is, no try counted and no name left, so no planted book can be promoted or given a ticket."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import UTC, date, datetime
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    history_bars,
    judge_board,
    judge_catalogue_tries,
    judge_counted,
    judge_fresh,
    judge_rung_market,
    judge_strategies,
    judge_tries,
)
from lab.judge_book import FULL
from lab.judge_final import OPENS, Silent, Verdict
from lab.judge_holdings import Holdings
from lab.worlds import YEAR

NOT_FRESH = "no paper ticket can be made"  #: how the prices' fault opens, no rung's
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
KEPT_RUNS = Path("judge", "known_answers.jsonl")  #: each whole run's faults, under KESTREL2_DATA
Job = tuple[str, int]


class Stated(NamedTuple):
    """Of `BOOKS_A_KIND` books, the fewest and most a rung refuses, and that pass them all."""

    refuses: Mapping[str, tuple[int, int]]  #: a rung not named: none to `FEW_REFUSED`
    passes: tuple[int, int]


FEW_REFUSED = 2  #: a rung that refused none of the diagnosis's books may refuse this many
#: The diagnosis's counts, widened about two spreads. Two stated afresh on 28 Dec: the walk refuses
#: no book of one setting (O723); the market takes off just the funds held (O742), so a true 1.0
#: passes. 0 of 20 seen: over 2 of 20 new come under 1 in 20 (Jeffreys); of 100 fresh, 0. Of a coin
#: toss's four floors the market's and chance's vote on real money: the market refused 100 of 100
#: fresh, before its mark was a fixed 3.0 (O860); the next run asks it at that.
SAID_BEFOREHAND = {
    "edge-1.0": Stated({"market": (0, 2), "crash": (0, 8), "luck": (0, 5)}, (18, 20)),
    "edge-1.3": Stated({"crash": (0, 8), "market": (0, 3)}, (11, 20)),
    "edge-1.5": Stated({"walk": (0, 12), "crash": (0, 4)}, (8, 20)),
    "no-skill": Stated(
        dict.fromkeys(("costs", "years", "crash"), (0, 20))
        | dict.fromkeys(("chance", "market"), (18, 20))
        | {"luck": (17, 20), "survival": (17, 20), "walk": (0, 2)},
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
        up = judge_board._marked(judge_board.BOARD_RUNGS, luck, judge_rung_market.REAL_MONEY)
        rung = partial(judge_board._asked, closes=on.closes, days=on.days)
        kept = judge_board.extend({}, up, rung, judge_board.FILED, names=(BOOK_NAME,))
        if BOOK_NAME not in kept:
            raise judge_board.Hung(f"{kind} {seed}: not answered in {judge_board.HUNG_AFTER:g}s")
        got = judge_board.answered(BOOK_NAME, up, kept[BOOK_NAME], on.closes, on.days)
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


def _rung_faults(kind: str, got: Sequence[Answer]) -> Iterator[str]:
    """Each rung outside what was stated of it, on either side; one stated and no longer asked
    refused none."""
    what = "true edges" if kind in WORTH else "books of no skill"
    for rung in dict.fromkeys((*got[0].asked, *SAID_BEFOREHAND[kind].refuses)):
        no, (least, most) = sum(rung in a.refused for a in got), _band(kind, rung)
        if no > most:
            yield f"{rung} refuses {what}: {no} of {len(got)} {kind} books, at most {most}"
        elif no < least:
            yield f"{rung} lets {what} by: refused {no} of {len(got)} {kind}, at least {least}"


def _edge_faults(kind: str, got: Sequence[Answer]) -> Iterator[str]:
    """What is wrong with how many true edges pass, and with what they earn."""
    passed = sum(a.verdict is Verdict.PASSED for a in got)
    least, most = SAID_BEFOREHAND[kind].passes
    if passed < least:
        yield f"only {passed} of {len(got)} {kind} books pass, at least {least}"
    elif passed > most:
        yield f"{passed} of {len(got)} {kind} books pass, at most {most}"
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
            continue
        out += _rung_faults(kind, books)
        if kind in WORTH:
            out += _edge_faults(kind, books)
        elif through := [a for a in books if a.verdict in OPENS]:
            out.append(f"{len(through)} of {len(books)} books of no skill were let through")
    return tuple(out)


def _told(no: int, band: tuple[int, int]) -> str:
    said = "" if band[0] <= no <= band[1] else ", NOT AS STATED"
    return f"{no} ({band[0]}-{band[1]}{said})"


def stale(data: Path, now: datetime) -> tuple[str, ...]:
    """The one fault of the prices a paper ticket reads, when they may not be bought on (RB-389)."""
    found = judge_fresh.faults(judge_fresh.reader(data, now), now, judge_board.funds())
    more = f" (and {len(found) - 1} more funds)" if len(found) > 1 else ""
    return (f"{NOT_FRESH}: {found[0]}{more}",) if found else ()


def tell(got: Answers, old: tuple[str, ...] = ()) -> Iterator[str]:
    """A plain line a rung, then a kind: what happened beside what was stated; then the verdict,
    with the prices' own fault, `old`, if any."""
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
            f"refused {said.count(Verdict.REFUSED)}, unproven {said.count(Verdict.UNPROVEN)}"
        )
    why = faults(got) + old
    yield f"RED: {'; '.join(why)}" if why else "GREEN: every rung answers as stated"


def keep(data: Path, ladder: str, why: Sequence[str], at: datetime) -> None:
    """THE ONE WRITER of `KEPT_RUNS`: a line a whole run, under the mark of the ladder it asked."""
    path = data / KEPT_RUNS
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps({"ladder": ladder, "faults": [*why], "ran": at.isoformat()}) + "\n")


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


def main(argv: list[str], now: datetime | None = None) -> int:
    """The whole check on `WORKERS` quiet processes, its faults kept; exits 1 when it is red. A
    ladder file changed while it ran is refused and nothing kept: no one ladder was asked."""
    if argv:
        raise SystemExit(f"python -m lab.known_answers takes nothing, not {' '.join(argv)}")
    data, ladder = Path(os.environ["KESTREL2_DATA"]), judge_counted.mark()
    on = prices(history_bars.reader(data), judge_board.funds())
    with ProcessPoolExecutor(WORKERS, get_context("spawn"), initializer=quiet) as pool:
        got = answers(on, mark(), mapper=lambda one, jobs: pool.map(one, jobs))
    at = now or datetime.now(UTC)
    why = faults(got) + (old := stale(data, at))
    sys.stdout.write("\n".join(tell(got, old)) + "\n")
    if judge_counted.digest(judge_counted.files()) != ladder:
        raise SystemExit("not kept: a file of the ladder changed while it was asked")
    keep(data, ladder, why, at)
    return 1 if why else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
