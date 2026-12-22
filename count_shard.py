"""Some seeds of every planted kind through this commit's own ladder: every rung's answer, figure and mark, kept; nothing kept in the desk's data."""

import json
import sys
from multiprocessing import Pool

from lab import judge_board as jb
from lab import judge_rates as r
from lab import judge_book, judge_planted, judge_results
from lab.judge_holdings import Holdings

r.RATE_KINDS["edge-0.8"] = (0.8, False)

# LIKE FOR LIKE: the markets exactly as main plants them (edges after 10 points a leg), the ladder charging the desk's 28.
_NEW, _DRIFT = judge_book.Costs, judge_planted._drift


def _as_main_plants(sharpe: float) -> float:
    judge_book.Costs = lambda: _NEW(5, 100, 5)
    try:
        return _DRIFT(sharpe)
    finally:
        judge_book.Costs = _NEW


judge_planted._drift = _as_main_plants


def one(job: tuple[str, int]) -> dict[str, object]:
    kind, seed = job
    closes, days = r.on_board(kind, seed)
    got = jb.asked_whole(r.ON_BOARD, closes, days)
    if got.final is None or got.to_come:
        raise SystemExit(f"no answer from {got.to_come}")
    up = jb._marked(jb.BOARD_RUNGS, 3.16)
    kept = judge_results.figures(Holdings(r.ON_BOARD, closes, days), up, got.said)
    return {
        "kind": kind,
        "seed": seed,
        "verdict": got.final.verdict.name,
        "refused": got.final.refused,
        "said": {n: list(s) for n, s in got.said.items()},
        "figures": kept,
    }


def main() -> None:
    first, last, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    jobs = [(kind, seed) for kind in r.RATE_KINDS for seed in range(first, last)]
    with Pool(4) as pool, open(out, "w", encoding="utf-8") as kept:
        for row in pool.imap(one, jobs, chunksize=1):
            kept.write(json.dumps(row, default=float) + "\n")


if __name__ == "__main__":
    main()
