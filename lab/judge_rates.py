"""judge_rates - THE WHOLE LADDER'S FROZEN BANDS, `python -m lab.judge_rates`: how often the one
final answer of every rung the board asks (`judge_board.asked_whole`) passes, and reaches the paper
trial or better, on 200 planted markets of 25 years of each kind. The bands are two binomial spreads
either side of what was counted, never moved without his words (O701, O716, O718, O719). Real
money's are of 28 Dec (O860), for the one fixed bar: seeds 3000-3599. Paper's are those of 24 Dec
(O757), of seeds 0-199 and 400-599: fakes 39 of 400. The ride's alone is his ruling of 22 Dec (none,
since O742). Since RB-377 the planted strategy is put on the board's ten lines and every rung is
asked, one try made, by the board's own path. Span, alive, command and stress read whole live lines
here, so a right one refuses none. The deep count asks seeds 200-399 afresh, every one, never fewer,
and a miss names the rung that refused most; `measured` counts seeds 0-199 again. The deep count is
kept under KESTREL2_DATA beside the ladder's code mark (`judge_counted`), so the board knows which
ladder it proves. Never cut to fit a fast check.

`python -m lab.judge_rates rungs` asks each rung ALONE of its own planted markets, on the seeds its
frozen answers name, and keeps one row a rung: how many it refused of those it must refuse, and
passed of those it must pass. The deep count keeps the same rows first."""

from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from desk import venues
from lab import (
    judge,
    judge_board,
    judge_board_crash,
    judge_counted,
    judge_final,
    judge_rung_crash,
    judge_strategies,
)
from lab.judge_final import Final, Verdict
from lab.judge_planted import FIRST_CLOSE, PERIOD, PLANTED_YEARS, planted_market
from lab.worlds import LAST_YEAR, SWING, YEAR

KEPT_RUNGS = Path("judge", "rung_rates.jsonl")  #: one row a rung, under KESTREL2_DATA
ON_BOARD = "planted strategy"  #: the name its holdings are asked under, no strategy's or rule's

RATE_KINDS = {  #: a planted strategy's kind -> its yearly Sharpe after costs; a ride of the market
    "edge-1.0": (1.0, False),
    "edge-0.7": (0.7, False),
    "edge-0.4": (0.4, False),
    "none": (0.0, False),
    "ride": (0.0, True),
}
PER_KIND = 200  #: planted markets a kind, each its own seed
FRESH_SEEDS = range(PER_KIND, 2 * PER_KIND)  #: the deep count's seeds, never those measured
COUNTED = {  #: (PASSED of 600, seeds 3000-3599, 28 Dec, O860; paper or better of 400, 24 Dec)
    "edge-1.0": (542, 400),
    "edge-0.7": (278, 395),
    "edge-0.4": (32, 287),
    "none": (0, 39),
    "ride": (0, 0),
}
MEASURED = {kind: (p // 3, t // 2) for kind, (p, t) in COUNTED.items()}  #: the same, of `PER_KIND`
Band = tuple[int, int]  #: the fewest and the most of `PER_KIND`


def band(count: float, of: int = PER_KIND) -> Band:
    """A measured count widened two binomial spreads either side, inside 0 and `of`."""
    spread = 2 * math.sqrt(count * (of - count) / of)
    return max(0, math.floor(count - spread)), min(of, math.ceil(count + spread))


BANDS = {kind: (band(p / 3), band(t / 2)) for kind, (p, t) in COUNTED.items()}  #: (PASSED, trial+)
BANDS["ride"] = ((0, 0), (0, 0))  #: a ride passing real money is red (O742), and none reaches paper


def _lines(seed: int, days: int) -> NDArray[np.int64]:
    """The board's nine other lines beside the planted one, in whole pence: eight risky lines of
    ordinary days and no drift, each its own; and cash, which pays a penny in a hundred pounds a
    quarter, so what the board takes off for cash leaves the Sharpe planted as it is."""
    risky = judge_strategies.KINDS - 2
    draws = np.random.default_rng((seed, 1)).standard_normal((days, risky))  #: never the line's own
    noise = FIRST_CLOSE * np.exp(np.cumsum(SWING * draws - SWING**2 / 2, axis=0))
    cash = FIRST_CLOSE + np.arange(days)[:, None] // (YEAR // 4)
    return np.hstack([np.rint(noise).astype(np.int64), cash])


def _fallen(closes: NDArray[np.int64], days: tuple[date, ...]) -> NDArray[np.int64]:
    """The planted line's own fall (`judge_final.crashed`: `CRASH_FALL` over `CRASH_DAYS` sessions
    of a held spell) put inside the first crash the board names, the 2008 one, as the board reads
    the crashes it names on their days and no other."""
    crash = judge_board_crash.named(days)[0]
    first = math.ceil(crash.first / PERIOD) * PERIOD + 2
    if not judge_board_crash.WARM < first < first + judge_final.CRASH_DAYS <= crash.last:
        raise ValueError(f"{crash.name}: no held spell of the planted market inside it")
    fall = np.clip((np.arange(len(closes)) - first) / (judge_final.CRASH_DAYS - 1), 0, 1)
    return np.rint(closes * (1 - judge_final.CRASH_FALL * fall)[:, None]).astype(np.int64)


def _days(sessions: int) -> tuple[date, ...]:
    """New York's own last `sessions` sessions to the end of `LAST_YEAR`: a market on made-up days
    lacks the one session of a named flash crash, and the board reads that crash as untested."""
    first, last = date(LAST_YEAR - PLANTED_YEARS, 1, 1), date(LAST_YEAR, 12, 31)
    return venues.sessions("US", first, last)[-sessions:]


def on_board(kind: str, seed: int) -> tuple[NDArray[np.int64], tuple[date, ...]]:
    """One kind's planted strategy on one seed, as the board is handed a strategy: ten lines' whole
    closes on New York's sessions of 25 whole years, the planted line first, cash last, and the
    holdings kept under `ON_BOARD` where the board reads a rule's own decisions."""
    sharpe, ride = RATE_KINDS[kind]
    market = judge_final.riding(seed) if ride else planted_market(seed, sharpe)
    return handed(market.closes, market.weights, seed, not ride)


def handed(
    line: NDArray[np.int64], weights: NDArray[np.int64], seed: int, falls: bool
) -> tuple[NDArray[np.int64], tuple[date, ...]]:
    """One planted line and what is held of it, as the board is handed them, however many years."""
    days = _days(len(line))
    closes = np.hstack([_fallen(line, days) if falls else line, _lines(seed, len(line))])
    decided = np.zeros(closes.shape, dtype=np.int64)  #: held from the close after it is decided
    decided[:-1, 0], decided[-1, 0] = weights[1:, 0], weights[-1, 0]
    judge_strategies.register(ON_BOARD, closes, decided, warm=1)  #: it holds from the first day
    return closes, days


def answered(kind: str, seed: int) -> judge_board.Answered:
    """What every rung of the board said of one planted strategy, joined, by the board's own hands
    (`judge_board.asked_whole`): no rung is asked here."""
    return judge_board.asked_whole(ON_BOARD, *on_board(kind, seed))


def one(job: tuple[str, int]) -> Final:
    """The whole board's final answer for one kind on one seed; a rung still to come is a fault."""
    got = answered(*job)
    if got.final is None or got.to_come:
        raise judge_final.Silent(f"no answer from {', '.join(got.to_come)}")
    return got.final


Mapper = Callable[[Callable[[tuple[str, int]], Final], list[tuple[str, int]]], Iterable[Final]]


def counted(
    seeds: range = FRESH_SEEDS, ask: Callable[[tuple[str, int]], Final] = one, mapper: Mapper = map
) -> judge.Finals:
    """Every kind asked on every seed, its answers in seed order."""
    jobs = [(kind, seed) for kind in RATE_KINDS for seed in seeds]
    out: dict[str, list[Final]] = {kind: [] for kind in RATE_KINDS}
    for (kind, _), got in zip(jobs, mapper(ask, jobs), strict=True):
        out[kind].append(got)
    return {kind: tuple(got) for kind, got in out.items()}


def missed(finals: judge.Finals, bands: dict[str, tuple[Band, Band]] = BANDS) -> list[str]:
    """Each kind outside its frozen bands, or not asked on `PER_KIND` seeds, naming the rung that
    refused most (`judge.most_refusing`)."""
    out = []
    for kind, ((plo, phi), (tlo, thi)) in bands.items():
        got = finals.get(kind, ())
        passed = sum(f.verdict is Verdict.PASSED for f in got)
        better = sum(f.verdict is not Verdict.REFUSED for f in got)
        if len(got) != PER_KIND or not (plo <= passed <= phi and tlo <= better <= thi):
            out.append(
                f"{kind} misses its bands: passed {passed} (frozen {plo}-{phi}), trial or better "
                f"{better} (frozen {tlo}-{thi}) of {len(got)}, refused most by "
                f"{judge.most_refusing(got)}"
            )
    return out


def tell(finals: judge.Finals) -> Iterator[str]:
    """Each kind's counts, and how often each rung refused it."""
    for kind, got in finals.items():
        said = Counter(f.verdict for f in got)
        by = Counter(name for f in got for name in f.refused).most_common()
        yield (
            f"{kind}: passed {said[Verdict.PASSED]}, paper trial {said[Verdict.PAPER_TRIAL]}, "
            f"refused {said[Verdict.REFUSED]} of {len(got)}; refusals by rung: "
            + (", ".join(f"{name} {n}" for name, n in by) or "none")
        )


def unasked(asked: Iterable[str]) -> tuple[str, ...]:
    """The rungs the board asks, or whose file is in `lab/`, that are not among `asked`."""
    board = {r.name for r in (*judge.WRITTEN, *judge_board.BOARD_RUNGS)}
    return tuple(sorted((board | set(judge_counted.landed())) - set(asked)))


def kept(
    data: Path, ladder: str, finals: judge.Finals, faults: list[str], asked: tuple[str, ...]
) -> str:
    """The deep count kept beside the mark of the ladder it asked; refused when a ladder file was
    changed while it ran, for then no one ladder was counted."""
    if judge_counted.digest(judge_counted.files()) != ladder:
        raise SystemExit("not kept: a file of the ladder changed while it was counted")
    rates = {kind: judge.counts(got)[:2] for kind, got in finals.items()}
    judge_counted.keep(data, ladder, rates, faults, datetime.now(), asked)
    return f"kept for ladder {ladder[: judge_counted.MARK_SHOWN]}"


def alone(rung: judge.Rung) -> dict[str, list[int]]:
    """One rung asked of its own planted markets, the crash rung of its planted accounts: how many
    it refused of those it must refuse, and passed of those it must pass, each [right, asked]."""
    got = {"refuse": [0, 0], "pass": [0, 0]}
    for world, frozen in judge.DOOR_COLUMNS[rung.name][1].items():
        seeds = range(frozen.markets)
        if rung.name == "crash":  #: the share of the fall taken is 1, as `proved` asks it
            passed = judge_rung_crash.passes(world, seeds, 1.0)
        else:
            plant = (rung.asked or judge.PLANTED)[world]
            passed = sum(rung.judge(judge.lived(plant, s), dict(rung.marks)) for s in seeds)
        side = got["pass" if frozen.passes else "refuse"]
        side[0] += passed if frozen.passes else frozen.markets - passed
        side[1] += frozen.markets
    return got


def keep_rungs(data: Path, ladder: str) -> str:
    """Every rung the board asks counted alone, in this process, and the rows put in place of the
    old ones whole; nothing is kept when a ladder file was changed while they were counted."""
    rows = [{"ladder": ladder, "rung": r.name, **alone(r)} for r in judge_board.BOARD_RUNGS]
    if judge_counted.digest(judge_counted.files()) != ladder:
        raise SystemExit("not kept: a file of the ladder changed while it was counted")
    path = data / KEPT_RUNGS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return chr(10).join(json.dumps(row) for row in rows)


def main(argv: list[str]) -> int:
    """`rungs`: each rung counted alone and kept (`keep_rungs`). Else the deep count on every
    core (`measured`: on seeds paper's bands were measured on, never kept): each kind's counts
    told, each miss named, the count kept; exits 1 on any miss."""
    if argv not in ([], ["measured"], ["rungs"]):
        raise SystemExit(f"python -m lab.judge_rates [measured | rungs], not {' '.join(argv)}")
    if argv == ["rungs"]:
        said = keep_rungs(Path(os.environ["KESTREL2_DATA"]), judge_counted.mark())
        sys.stdout.write(said + chr(10))
        return 0
    seeds = range(PER_KIND) if argv else FRESH_SEEDS
    data = None if argv else Path(os.environ["KESTREL2_DATA"])  #: a count with no home is refused
    ladder = judge_counted.mark()
    if data is not None:  #: first, so a night cut off later still has them
        sys.stdout.write(keep_rungs(data, ladder) + chr(10))
    with ProcessPoolExecutor(mp_context=get_context("spawn")) as pool:
        finals = counted(seeds, mapper=lambda ask, jobs: pool.map(ask, jobs, chunksize=4))
    asked = tuple(answered("none", seeds[0]).said)  #: read off a planted answer, never listed
    faults = missed(finals) + [f"{rung}: not asked by this count" for rung in unasked(asked)]
    told = [*tell(finals), f"rungs asked: {', '.join(asked)}", *faults]
    told.append("RED" if faults else "green")
    told += [] if data is None else [kept(data, ladder, finals, faults, asked)]
    sys.stdout.write(chr(10).join(told) + chr(10))
    return 1 if faults else 0


if __name__ == "__main__":  #: the nightly deep count
    sys.exit(main(sys.argv[1:]))
