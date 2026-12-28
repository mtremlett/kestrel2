"""If CHANCE voted again for real money at its present mark, 0.99: what would it cost, what catch?
On a count/ branch alone, never merged; no mark is changed and none is chosen from the result.

RULE, WRITTEN AND PUSHED BEFORE THE RUN: chance's vote is worth proposing if it refuses at least 95
in 100 no-skill books (570 of 600), AND costs at most 1 in 20 of the real-money passes at 1.0 (20 of
404), AND at most 1 in 5 at 0.7 (16 of 83). 0.4 and rides are told, not judged.

ASKED: the chance rung of the board by the board's own hand (`judge_board._asked`) on the books
`judge_rates.on_board` builds. The passes are those of the kept count (run 52185934206, ladder
2c4e8d90e228), in chance_passes.json; no skill and rides are seeds 0-599. The first four books of
each kind are asked of the whole ladder too: its chance answer must be the same one, and its
verdict PASSED where the kept count says so."""

import csv
import json
from multiprocessing import Pool
from pathlib import Path

from lab import judge_board, judge_counted
from lab import judge_rates as r
from lab.judge_final import Verdict

(CHANCE,) = (g for g in judge_board.BOARD_RUNGS if g.name == "chance")


def ask(job):
    closes, days = r.on_board(*job)
    return judge_board._asked(r.ON_BOARD, CHANCE, closes, days)


def whole(job):
    got = r.answered(*job)
    return got.said["chance"].passed, got.final.verdict is Verdict.PASSED


if __name__ == "__main__":
    assert judge_counted.mark().startswith("2c4e8d90e228") and dict(CHANCE.marks) == {"beaten": 0.99}
    kept = json.loads(Path("chance_passes.json").read_text(encoding="utf-8"))
    books = {k: kept[k] for k in ("edge-1.0", "edge-0.7", "edge-0.4")} | {k: list(range(600)) for k in ("none", "ride")}
    assert {k: len(v) for k, v in books.items()} == {"edge-1.0": 404, "edge-0.7": 83, "edge-0.4": 7, "none": 600, "ride": 600}
    jobs = [(k, s) for k, seeds in books.items() for s in seeds]
    few = [(k, s) for k, seeds in books.items() for s in seeds[:4]]
    with Pool(4) as pool:
        got = dict(zip(jobs, pool.imap(ask, jobs, chunksize=4), strict=True))
        with open("chance.csv", "w", newline="", encoding="utf-8") as out:
            csv.writer(out).writerows([("kind", "seed", "chance_passes"), *((*j, "yes" if y else "no") for j, y in got.items())])
        for job, (said, passed) in zip(few, pool.imap(whole, few), strict=True):
            assert said == got[job] and passed == (job[0].startswith("edge")), (job, said, passed)
    print(f"the whole ladder gives the same chance answer on {len(few)} books")
    no = {k: sum(not got[k, s] for s in seeds) for k, seeds in books.items()}
    for k, seeds in books.items():
        print(f"{k}: chance refuses {no[k]} of {len(seeds)}, passes {len(seeds) - no[k]}")
    print("rule:", {"no-skill": no["none"] >= 570, "1.0": no["edge-1.0"] <= 20, "0.7": no["edge-0.7"] <= 16})
