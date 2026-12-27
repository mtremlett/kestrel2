"""The known answers of the commit under this one, on the ten funds' closes asked fresh of the desk's own free source (desk.archive), by lab.known_answers itself. On a count/ branch alone, never merged; no price is kept or printed."""
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from desk import archive
from lab import judge_board, judge_catalogue_tries, judge_counted, known_answers as k, ladder


def door(line):
    got = archive.fetch(replace(line, adjusted=True), ladder.END + timedelta(1))
    return [b for b in got if b.day <= ladder.END]


if __name__ == "__main__":
    assert Path(judge_board.__file__).resolve().is_relative_to(Path.cwd().resolve()), judge_board.__file__
    print("asked of", subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip(), judge_counted.mark()[:12], flush=True)
    on = k.prices(door, judge_board.funds())
    print("sessions", len(on.days), on.days[0], on.days[-1], flush=True)
    if sys.argv[1:] == ["prices"]:
        sys.exit(0)
    with ProcessPoolExecutor(4) as pool:
        got = k.answers(on, k.mark(), mapper=lambda one, jobs: pool.map(one, jobs))
    lines = list(k.tell(got))
    print("ladder", judge_counted.mark()[:12], "luck mark", k.mark(), "real money", getattr(judge_catalogue_tries, "real_money", lambda: "the rung's own")())
    print("\n".join(lines))
    print({kind: Counter(a.verdict.name for a in books) for kind, books in got.items()})
    row = {"ladder": judge_counted.mark(), "told": lines, "books": {kind: [[a.verdict.name, list(a.refused), a.sharpe] for a in v] for kind, v in got.items()}}
    Path("known.json").write_text(json.dumps(row), encoding="utf-8")
