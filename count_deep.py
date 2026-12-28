"""The ladder of the commit under this one with ONE change made in memory: real money's market mark is a fixed 3.0, no count of tries.
Planted books alone, on seeds never read before (3000-3599). On a count/ branch alone, never merged; it proves no ladder and is kept nowhere."""
import json
import sys
from multiprocessing import Pool

import numpy as np

from lab import judge_board, judge_book, judge_catalogue_tries, judge_counted, judge_final, judge_rung_market
from lab import judge_planted as p
from lab import judge_rates as r
from lab.judge_holdings import Holdings
from lab.worlds import SWING, YEAR

MARK = 3.0
judge_catalogue_tries.real_money = lambda extra=(): MARK
KINDS = [*r.RATE_KINDS, "timer-up"]  # timer-up: no skill, half its days in a fund that rises at a yearly Sharpe of 0.5


def board(kind, seed):
    if kind != "timer-up":
        return r.on_board(kind, seed)
    n = p.PLANTED_YEARS * YEAR
    held = np.where(np.arange(n) % p.PERIOD < p.HELD, judge_book.TAKEN, 0).astype(np.int64)[:, None]
    moves = SWING * np.random.default_rng(seed).standard_normal(n) + 0.5 * SWING / YEAR**0.5
    return r.handed(np.rint(p.FIRST_CLOSE * np.exp(np.cumsum(moves))).astype(np.int64)[:, None], held, seed, True)


def one(job):
    closes, days = board(*job)
    got = judge_board.asked_whole(r.ON_BOARD, closes, days)
    if got.final is None or got.to_come:
        raise judge_final.Silent(f"no answer from {', '.join(got.to_come)}")
    left = judge_rung_market.left(Holdings(r.ON_BOARD, closes, days))
    return [*job, got.final.verdict.name, list(got.final.refused), got.said["chance"].passed, left and left[0]]


if __name__ == "__main__":
    first, past, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    jobs = [(k, s) for k in KINDS for s in range(first, past)]
    with Pool(4) as pool:
        rows = list(pool.imap(one, jobs, chunksize=1))
    with open(out, "w", encoding="utf-8") as kept:
        json.dump({"code": judge_counted.digest(judge_counted.files()), "market_mark": MARK, "first": first, "rows": rows}, kept)
