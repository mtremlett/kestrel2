"""Seeds of every planted kind asked of the ladder of the commit under this one, by `lab.judge_rates` itself: python count_deep.py <first> <past> <out>. On a count/ branch alone, never merged."""

import json
import sys
from multiprocessing import Pool

from lab import judge, judge_board, judge_counted
from lab import judge_rates as r


def main() -> None:
    first, past, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    with Pool(4) as pool:
        told = r.counted(range(first, past), r.one, lambda f, jobs: pool.imap(f, jobs, chunksize=1))
    row = {
        "ladder": judge_counted.digest(judge_counted.files()),
        "asked": sorted({x.name for x in (*judge.WRITTEN, *judge_board.BOARD_RUNGS)}),
        "first": first,
        "kinds": {k: [[f.verdict.name, list(f.refused)] for f in v] for k, v in told.items()},
    }
    with open(out, "w", encoding="utf-8") as kept:
        json.dump(row, kept)
    sys.stdout.write("\n".join(r.tell(told)) + "\n")


if __name__ == "__main__":
    main()
