"""One reading of the final planted count: some seeds of every kind through this commit's own ladder. Never merged.

python count_shard.py <reading a|b|c|d> <first> <past the last> <out>
a: markets exactly as main plants them, the ladder at its own cost table; b: planted at that table too;
c, d: ladder and planting at the paper table, 6 bp, 117 pence, and 14 or 18 bp of half spread and slippage."""

import hashlib
import json
import sys
from multiprocessing import Pool

from lab import judge_book

READING = sys.argv[1]
OWN = judge_book.Costs()
PAPER = {"c": (6, 117, 14), "d": (6, 117, 18)}
if READING in PAPER:  # as run.py's charge() does, before any other module has read the schedule
    c = PAPER[READING]
    judge_book.Costs.__init__.__defaults__ = c
    judge_book.Costs.commission_bp, judge_book.Costs.minimum, judge_book.Costs.half_spread_bp = c

from lab import judge_board as jb  # noqa: E402
from lab import judge_counted, judge_planted, judge_results  # noqa: E402
from lab import judge_rates as r  # noqa: E402
from lab.judge_holdings import Holdings  # noqa: E402

FIRST, PAST = int(sys.argv[2]), int(sys.argv[3])
if FIRST < 200:
    r.RATE_KINDS["edge-0.8"] = (0.8, False)
if READING == "a":
    _NEW, _DRIFT = judge_book.Costs, judge_planted._drift

    def _as_main_plants(sharpe: float) -> float:
        judge_book.Costs = lambda: _NEW(5, 100, 5)  # main's table
        try:
            return _DRIFT(sharpe)
        finally:
            judge_book.Costs = _NEW

    judge_planted._drift = _as_main_plants
CHARGED = judge_book.Costs()
CHARGED = (CHARGED.commission_bp, CHARGED.minimum, CHARGED.half_spread_bp)
MAINS = json.load(open("mains_markets.json", encoding="utf-8"))


def market(kind: str) -> str:
    closes, _ = r.on_board(kind, 5000)
    return hashlib.sha256(closes.astype("<i8").tobytes()).hexdigest()


def prove() -> None:
    """The reading is the one it says, or nothing is counted."""
    want = PAPER.get(READING, (OWN.commission_bp, OWN.minimum, OWN.half_spread_bp))
    assert CHARGED == want, (CHARGED, want)
    same = {k: market(k) == MAINS[k] for k in MAINS}
    # no edge pays its costs too, so every kind but the ride moves with the table it is planted at
    assert same == {k: READING == "a" or k == "ride" for k in MAINS}, same


def one(job: tuple[str, int]) -> dict[str, object]:
    kind, seed = job
    closes, days = r.on_board(kind, seed)
    got = jb.asked_whole(r.ON_BOARD, closes, days)
    if got.final is None or got.to_come:
        raise SystemExit(f"no answer from {got.to_come}")
    up = jb._marked(jb.BOARD_RUNGS, 3.16)
    return {
        "reading": READING,
        "kind": kind,
        "seed": seed,
        "verdict": got.final.verdict.name,
        "refused": got.final.refused,
        "size": got.final.size,
        "said": {n: list(s) for n, s in got.said.items()},
        "figures": judge_results.figures(Holdings(r.ON_BOARD, closes, days), up, got.said),
        "costs": CHARGED,
        "ladder": judge_counted.mark(),
    }


def main() -> None:
    prove()
    jobs = [(kind, seed) for kind in r.RATE_KINDS for seed in range(FIRST, PAST)]
    with Pool(4) as pool, open(sys.argv[4], "w", encoding="utf-8") as kept:
        for row in pool.imap(one, jobs, chunksize=1):
            kept.write(json.dumps(row, default=float) + "\n")
    print(READING, CHARGED, judge_counted.mark(), len(jobs), "asked")


if __name__ == "__main__":
    main()
