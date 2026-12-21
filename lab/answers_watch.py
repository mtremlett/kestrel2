"""answers_watch - DOES A RUNG NEED LOOKING AT? GREEN, RED OR NOT RUN, WITH ITS DATE. (RB-385)

`python -m lab.answers_watch` reads the newest kept answer of every strategy the board has judged
and says a plain line a rung: how many it refused, and in capitals when it refused EVERY one or
passed every one. Its last line, alone with `morning`, is for the 07:15 read. RED: the last run of
`lab.known_answers` found a rung away from what was stated, or a rung refused every real strategy,
for then the strategies are alike or the rung is at fault. NOT RUN: no such run of the ladder as it
is now in the last day. It exits 0 on GREEN alone, judges nothing, asks no rung, writes nothing."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from lab import judge_counted, judge_final, judge_results, known_answers

#: rungs that read the ten funds and never the strategy: passing every one is right
READ_THE_FUNDS = frozenset({"span", "alive", "command"})
FRESH_FOR = timedelta(hours=24)  #: the check runs nightly: an older run is last night's missing
Rows = Mapping[str, Mapping[str, Any]]


def _refused(rows: Rows) -> dict[str, tuple[int, int]]:
    """Each rung, by name: how many strategies it refused, of how many it was asked."""
    out = {}
    for rung in sorted({rung for row in rows.values() for rung in row["rungs"]}):
        said = [bool(row["rungs"][rung][0]) for row in rows.values() if rung in row["rungs"]]
        out[rung] = (said.count(False), len(said))
    return out


def told(rows: Rows, ladder: str) -> Iterator[str]:
    """How many strategies are read and how many of their answers the ladder as it is now gave (an
    answer from before a rung was mended still counts here), then each rung's line."""
    now = sum(row.get("ladder") == ladder for row in rows.values())
    yield f"{len(rows)} real strategies' newest answers read, {now} from the ladder as it is now"
    for rung, (no, asked) in _refused(rows).items():
        if no == asked:
            yield f"{rung}: REFUSED EVERY ONE of the {asked} it was asked"
        elif no:
            yield f"{rung}: refused {no} of {asked}"
        elif rung in READ_THE_FUNDS:
            yield f"{rung}: passed every one of {asked}, as it should: it reads the funds alone"
        else:
            yield f"{rung}: PASSED EVERY ONE of the {asked} it was asked"


def morning(rows: Rows, runs: list[dict[str, Any]], ladder: str, now: datetime) -> str:
    """The one line: GREEN, RED or NOT RUN, the last run's day, and every rung to look at."""
    why = [
        f"look at this rung: {rung} refused every one of {asked} real strategies"
        for rung, (no, asked) in _refused(rows).items()
        if no == asked
    ]
    state, when = "NOT RUN", "never"
    if runs:
        last, ran = runs[-1], datetime.fromisoformat(runs[-1]["ran"])
        when = f"{ran:%Y-%m-%d %H:%M} UTC"
        why = [f"look at this rung: {fault}" for fault in last["faults"]] + why
        if last["ladder"] != ladder:
            why.insert(0, "the ladder has changed since")
        elif timedelta(0) <= now - ran < FRESH_FOR:
            state = "RED" if why else "GREEN"
    return "; ".join([f"KNOWN ANSWERS {state}, last run {when}", *why])


def main(argv: list[str], data: Path, now: datetime | None = None) -> int:
    """The watch's lines on what is kept under `data`, or with `morning` the last alone."""
    if argv not in ([], ["morning"]):
        raise SystemExit(f"python -m lab.answers_watch [morning], not {' '.join(argv)}")
    rows, ladder = judge_results.newest(data), judge_counted.mark()
    runs: list[dict[str, Any]] = [
        dict(r) for r in judge_final._rows(data / known_answers.KEPT_RUNS)
    ]
    line = morning(rows, runs, ladder, now or datetime.now(UTC))
    sys.stdout.write("\n".join([*([] if argv else told(rows, ladder)), line]) + "\n")
    return 0 if line.startswith("KNOWN ANSWERS GREEN") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], Path(os.environ["KESTREL2_DATA"])))
