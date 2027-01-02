"""strategy_page - ONE PAGE OF EVERY STRATEGY IN CODE, WITH WHERE IT STANDS (RB-1276).

`python -m lab.strategy_page` writes `strategies.md` beside the ladder's answers, under
KESTREL2_DATA. It reads the kept answers, the tickets and the stops; it judges nothing, asks no
price and writes no other file."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from desk import ticket_answers
from desk.command_names import ROOT
from desk.strategy import STRATEGIES
from lab import card_board, death_watch, judge_board, judge_results, ladder_limits
from lab.verdict_parts import _keep

PAGE = judge_results.RESULTS.with_name("strategies.md")


def _verdict(row: Mapping[str, Any] | None) -> str:
    """The last verdict and the rungs failed on, in the words of the ladder's table."""
    if row is None:
        return "not judged yet"
    failed = [judge_results._rung(n, a) for n, a in row["rungs"].items() if not a[0]]
    return (
        f"{judge_results._verdict(row).upper()}; FAILED ON {', '.join(failed) or 'no rung'}"
        f"; judged {str(row['judged'])[:10]}"
    )


def main(env: Mapping[str, str]) -> int:
    """Write the page; a kept file that cannot be read stops it, by name."""
    data = Path(env["KESTREL2_DATA"])
    answers = judge_results.newest(data)
    handed = ticket_answers.handed(data / ROOT)
    held = {ticket.strategy for ticket in handed.tickets}
    file = data / ROOT / death_watch.DEATH_STOPS
    kept = file.read_text(encoding="utf-8") if file.exists() else "{}"  # bounded: a row a stop
    stops = json.loads(kept)
    code = {*judge_board.askable(), *card_board.names(), *STRATEGIES}
    lines = []
    for name in sorted(code | set(answers)):
        state = "on a paper ticket" if ticket_answers.said(name) in held else "not on paper"
        if stop := stops.get(name):
            also = f", still {state}" if ticket_answers.said(name) in held else ""
            state = f"stopped on {stop['day']}: {stop['why']}{also}"
        gone = "" if name in code else " (no code has this name now)"
        lines.append(f"- {name}: {state}; {_verdict(answers.get(name))}{gone}")
    tickets = f"of the close of {handed.day}" if handed.day else "none written"
    head = [
        f"# {len(lines)} strategies, page made {datetime.now(UTC):%Y-%m-%d %H:%M} UTC",
        f"Paper tickets: {tickets}. {handed.no_buys}".rstrip(),
        "Not covered: the rule sheets not yet coded. They are not in this repository.",
        "",
        *ladder_limits.told(len(answers)),
    ]
    (data / PAGE).parent.mkdir(parents=True, exist_ok=True)
    _keep(data / PAGE, "\n".join(head + lines) + "\n")
    sys.stdout.write(f"{len(lines)} strategies written to {data / PAGE}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(os.environ))
