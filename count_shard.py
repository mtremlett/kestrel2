"""Some seeds of every planted kind through b8897377's own ladder, never merged: python count_shard.py <a|b> <first> <past> <out>. a: planted as main plants; b: planted at the new costs, 6 bp, 117 pence, 22 bp, judged at main's own."""

import hashlib
import json
import sys
from multiprocessing import Pool

from lab import judge_book, judge_planted
from lab import judge_rates as r

READING = sys.argv[1]
_NEW, _DRIFT = judge_book.Costs, judge_planted._drift


def _dearer(sharpe: float) -> float:
    judge_book.Costs = lambda: _NEW(6, 117, 22)
    try:
        return _DRIFT(sharpe)
    finally:
        judge_book.Costs = _NEW


if READING == "b":
    judge_planted._drift = _dearer


def main() -> None:
    first, last, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    want = json.load(open(f"markets_{READING}.json", encoding="utf-8"))
    got = {k: hashlib.sha256(r.on_board(k, 5000)[0].astype("<i8").tobytes()).hexdigest() for k in want}
    assert got == want, "not the markets this reading says"
    with Pool(4) as pool:
        told = r.counted(range(first, last), r.one, lambda f, jobs: pool.imap(f, jobs, chunksize=1))
    rows = {k: [[first + i, f.verdict.name, list(f.refused)] for i, f in enumerate(v)] for k, v in told.items()}
    with open(out, "w", encoding="utf-8") as kept:
        json.dump(rows, kept)
    sys.stdout.write("\n".join(r.tell(told)) + "\n")


if __name__ == "__main__":
    main()
