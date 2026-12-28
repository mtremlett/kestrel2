"""The two stale known answers, asked on FRESH seeds. On a count/ branch alone, never merged; no price
is kept or printed. WRITTEN AND PUSHED BEFORE ANY FRESH SEED WAS ASKED:

FORMULA. Seeds 100-119 gave k = 0 misses in n = 20 for each of three counts: walk refusing no-skill,
market refusing edge-1.0, edge-1.0 not passing. The most misses allowed in 20 new books is the
least m with P(X > m) <= 5%, X the misses in 20 new given 0 of 20 seen, Jeffreys' prior
(beta-binomial, a = 0.5, b = 20.5). P(X > 1) = 11.1%, P(X > 2) = 4.5%, so m = 2:
  walk refuses 0-2 of 20 no-skill; market refuses 0-2 of 20 edge-1.0; 18-20 of 20 edge-1.0 pass.
Every other statement stands as it is in lab.known_answers.
SEEDS. 1000-1099, five sets of 20. JUDGED: each set must be inside every range; one outside is
reported as a miss and no range is widened for it."""

import json
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import timedelta
from functools import partial
from pathlib import Path

from desk import archive
from lab import judge_board, judge_counted, known_answers as k, ladder

KINDS, SEEDS, SET = ("edge-1.0", "no-skill"), range(1000, 1100), k.BOOKS_A_KIND


def most(n=20, prior=0.5):
    def beta(a, b):
        return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)

    p = [math.comb(n, x) * math.exp(beta(prior + x, 2 * n + prior - x) - beta(prior, n + prior)) for x in range(n + 1)]
    return next(m for m in range(n + 1) if sum(p[m + 1 :]) <= 0.05)


def door(line):
    got = archive.fetch(replace(line, adjusted=True), ladder.END + timedelta(1))
    return [b for b in got if b.day <= ladder.END]


if __name__ == "__main__":
    m = most()
    assert m == 2, m
    said = k.SAID_BEFOREHAND
    said["edge-1.0"] = k.Stated({**said["edge-1.0"].refuses, "market": (0, m)}, (SET - m, SET))
    said["no-skill"] = k.Stated({**said["no-skill"].refuses, "walk": (0, m)}, (0, 0))
    on = k.prices(door, judge_board.funds())
    print("ladder", judge_counted.mark()[:12], "luck mark", k.mark(), "sessions", len(on.days), on.days[0], on.days[-1], flush=True)
    jobs = [(kind, seed) for kind in KINDS for seed in SEEDS]
    with ProcessPoolExecutor(4) as pool:
        got = dict(zip(jobs, pool.map(partial(k.ask, on, k.mark()), jobs), strict=True))
    row = {"ladder": judge_counted.mark(), "books": [[*job, a.verdict.name, list(a.refused), a.sharpe] for job, a in got.items()]}
    Path("known.json").write_text(json.dumps(row), encoding="utf-8")
    for kind in KINDS:
        for start in [*range(SEEDS.start, SEEDS.stop, SET), None]:
            seeds = SEEDS if start is None else range(start, start + SET)
            books = [got[kind, s] for s in seeds]
            name = f"{kind} {seeds.start}-{seeds.stop - 1}"
            print(name, dict(Counter(a.verdict.name for a in books)), "refused by", dict(Counter(r for a in books for r in a.refused)), "sharpe", round(sum(a.sharpe for a in books) / len(books), 3))
            if start is not None:
                why = [*k._rung_faults(kind, books), *(k._edge_faults(kind, books) if kind in k.WORTH else ())]
                why += [f"let through: {a.verdict.name} {a.refused}" for a in books if kind == "no-skill" and a.verdict is not k.Verdict.REFUSED]
                print("   ", "OUTSIDE: " + "; ".join(why) if why else "inside every range", flush=True)
