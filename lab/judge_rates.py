"""judge_rates - THE WHOLE LADDER'S FROZEN BANDS, `python -m lab.judge_rates`: how often the one
final answer of every rung (`judge_final.answer`) passes, and reaches the paper trial or better, on
200 planted markets of 25 years of each kind. Measured on seeds 0-199 (18 Dec, his 09:05 word,
O460: "re-measure the marks on the full seven-rung ladder, using planted markets only, before any
real price is seen"), frozen two binomial spreads either side before any real price is read, and
never moved without his words. The deep count asks seeds 200-399 afresh, every one, never fewer,
and a miss names the rung that refused most; `measured` counts seeds 0-199 again. The deep count is
kept under KESTREL2_DATA beside the ladder's code mark (`judge_counted`), so the board knows which
ladder it proves. Never cut to fit a fast check."""

from __future__ import annotations

import math
import os
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from multiprocessing import get_context
from pathlib import Path

from lab import judge, judge_counted, judge_final
from lab.judge_final import Final, Verdict

RATE_KINDS = {  #: a planted strategy's kind -> its yearly Sharpe after costs; a ride of the market
    "edge-1.0": (1.0, False),
    "edge-0.7": (0.7, False),
    "edge-0.4": (0.4, False),
    "none": (0.0, False),
    "ride": (0.0, True),
}
PER_KIND = 200  #: planted markets a kind, each its own seed
FRESH_SEEDS = range(PER_KIND, 2 * PER_KIND)  #: the deep count's seeds, never those measured
MEASURED = {  #: of seeds 0-199, 18 Dec: (PASSED, the paper trial or better)
    "edge-1.0": (163, 195),
    "edge-0.7": (79, 148),
    "edge-0.4": (9, 40),
    "none": (0, 0),
    "ride": (0, 0),
}
Band = tuple[int, int]  #: the fewest and the most of `PER_KIND`


def band(count: int, of: int = PER_KIND) -> Band:
    """A measured count widened two binomial spreads either side, inside 0 and `of`."""
    spread = 2 * math.sqrt(count * (of - count) / of)
    return max(0, math.floor(count - spread)), min(of, math.ceil(count + spread))


BANDS = {kind: (band(p), band(t)) for kind, (p, t) in MEASURED.items()}  #: (PASSED, trial+)


def one(job: tuple[str, int]) -> Final:
    """The whole ladder's answer for one kind's planted strategy on one seed's market, crash
    named; a ride's book is the market's own."""
    kind, seed = job
    sharpe, ride = RATE_KINDS[kind]
    strategy, named = judge_final.crashed(seed, sharpe)
    return judge_final.answer(judge_final.riding(seed) if ride else strategy, named, seed)


Mapper = Callable[[Callable[[tuple[str, int]], Final], list[tuple[str, int]]], Iterable[Final]]


def counted(
    seeds: range = FRESH_SEEDS,
    ask: Callable[[tuple[str, int]], Final] = one,
    mapper: Mapper = map,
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


COUNTED_RUNGS = (
    judge_final.LUCK,
    judge_final.SURVIVAL,
    *judge_final.STRATEGY_RUNGS,
)  #: rungs counted


def unasked() -> str:
    """The rungs of the ladder this count never asks, said beside its figures."""
    left = sorted({r.name for r in judge.WRITTEN} - set(COUNTED_RUNGS))
    return f"rungs this count does not ask: {', '.join(left) or 'none'}"


def kept(data: Path, ladder: str, finals: judge.Finals, faults: list[str]) -> str:
    """The deep count kept beside the mark of the ladder it asked; refused when a ladder file was
    changed while it ran, for then no one ladder was counted."""
    if judge_counted.digest(judge_counted.files()) != ladder:
        raise SystemExit("not kept: a file of the ladder changed while it was counted")
    rates = {kind: judge.counts(got)[:2] for kind, got in finals.items()}
    judge_counted.keep(data, ladder, rates, faults, datetime.now())
    return f"kept for ladder {ladder[: judge_counted.MARK_SHOWN]}"


def main(argv: list[str]) -> int:
    """The deep count on every core (`measured`: on the seeds the bands were measured on, never
    kept): each kind's counts told, each miss named, the count kept; exits 1 on any miss."""
    if argv not in ([], ["measured"]):
        raise SystemExit(f"python -m lab.judge_rates [measured], not {' '.join(argv)}")
    seeds = range(PER_KIND) if argv else FRESH_SEEDS
    data = None if argv else Path(os.environ["KESTREL2_DATA"])  #: a count with no home is refused
    ladder = judge_counted.mark()
    with ProcessPoolExecutor(mp_context=get_context("spawn")) as pool:
        finals = counted(seeds, mapper=lambda ask, jobs: pool.map(ask, jobs, chunksize=4))
    faults = missed(finals)
    told = [*tell(finals), unasked(), *faults, "RED" if faults else "green"]
    told += [] if data is None else [kept(data, ladder, finals, faults)]
    sys.stdout.write(chr(10).join(told) + chr(10))
    return 1 if faults else 0


if __name__ == "__main__":  #: the nightly deep count
    sys.exit(main(sys.argv[1:]))
