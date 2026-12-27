"""Seeds of every planted kind asked of the ladder of the commit under this one, by lab.judge_rates itself. On a count/ branch alone, never merged."""
import json
import sys
from multiprocessing import Pool

from lab import judge_catalogue_tries, judge_counted
from lab import judge_rates as r

if __name__ == "__main__":
    first, past, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    with Pool(4) as pool:
        told = r.counted(range(first, past), r.one, lambda f, jobs: pool.imap(f, jobs, chunksize=1))
    row = {"ladder": judge_counted.digest(judge_counted.files()), "asked": list(r.answered("none", first).said), "first": first,
           "real_money": judge_catalogue_tries.real_money(), "tries": judge_catalogue_tries.ledger(),
           "kinds": {k: [[f.verdict.name, list(f.refused)] for f in v] for k, v in told.items()}}
    with open(out, "w", encoding="utf-8") as kept:
        json.dump(row, kept)
