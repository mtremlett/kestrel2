"""Each planted book's verdict and luck figure, seeds asked of the ladder of the commit under this one by `lab.judge_rates` itself: python count_bands.py <first> <past> <out>. On a count/ branch alone, never merged."""

import json
import sys
from multiprocessing import Pool

from lab import judge_counted
from lab import judge_rates as r


def ask(job: tuple[str, int]) -> list[object]:
    got = r.answered(*job)
    return [got.final.verdict.name, list(got.final.refused), got.said["luck"].figure]


def main() -> None:
    first, past, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    with Pool(4) as pool:
        kinds = {k: pool.map(ask, [(k, s) for s in range(first, past)], chunksize=1) for k in r.RATE_KINDS}
    row = {"ladder": judge_counted.digest(judge_counted.files()), "first": first, "kinds": kinds}
    with open(out, "w", encoding="utf-8") as kept:
        json.dump(row, kept)


if __name__ == "__main__":
    main()
