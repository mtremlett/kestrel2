"""answers_watch - HAS A RUNG SAID THE SAME THING TO EVERY REAL STRATEGY? (RB-385)

`python -m lab.answers_watch` reads the newest kept answer of every strategy the board has judged
and says a plain line a rung: how many it refused, and in capitals when it refused EVERY one or
passed every one, for then either the strategies are alike or the rung is at fault. It reports: it
judges no strategy, no rung is asked, and nothing is written. Whether the rung still knows a true
edge is `lab.known_answers`' question."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from lab import judge_counted, judge_results

#: rungs that read the ten funds and never the strategy: passing every one is right
READ_THE_FUNDS = frozenset({"span", "alive", "command"})


def told(rows: Mapping[str, Mapping[str, Any]], ladder: str) -> Iterator[str]:
    """How many strategies are read and how many of their answers the ladder as it is now gave (an
    answer from before a rung was mended still counts here), then each rung's line."""
    now = sum(row.get("ladder") == ladder for row in rows.values())
    yield f"{len(rows)} real strategies' newest answers read, {now} from the ladder as it is now"
    for rung in sorted({rung for row in rows.values() for rung in row["rungs"]}):
        said = [bool(row["rungs"][rung][0]) for row in rows.values() if rung in row["rungs"]]
        no, asked = said.count(False), len(said)
        if no == asked:
            yield f"{rung}: REFUSED EVERY ONE of the {asked} it was asked"
        elif no:
            yield f"{rung}: refused {no} of {asked}"
        elif rung in READ_THE_FUNDS:
            yield f"{rung}: passed every one of {asked}, as it should: it reads the funds alone"
        else:
            yield f"{rung}: PASSED EVERY ONE of the {asked} it was asked"


def main(argv: list[str], data: Path) -> int:
    """The watch's lines on the answers kept under `data`; it never fails on what it finds."""
    if argv:
        raise SystemExit(f"python -m lab.answers_watch takes nothing, not {' '.join(argv)}")
    lines = told(judge_results.newest(data), judge_counted.mark())
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], Path(os.environ["KESTREL2_DATA"])))
