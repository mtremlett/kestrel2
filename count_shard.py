"""Some seeds of every planted kind through this commit's own ladder (his O701: today's count of fakes). It writes what each was told, keeps nothing in the desk's data."""

import json
import sys
from multiprocessing import Pool

from lab import judge_rates as r


def main() -> None:
    first, last, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    with Pool(4) as pool:
        got = r.counted(range(first, last), r.one, lambda f, jobs: pool.imap(f, jobs, chunksize=1))
    rows = {k: [[first + i, f.verdict.name, list(f.refused)] for i, f in enumerate(v)] for k, v in got.items()}
    with open(out, "w", encoding="utf-8") as kept:
        json.dump(rows, kept)
    sys.stdout.write("\n".join(r.tell(got)) + "\n")


if __name__ == "__main__":
    main()
