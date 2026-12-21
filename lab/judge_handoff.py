"""judge_handoff - THE TICKETS HANDED TO THE DESK, `python -m lab.judge_handoff` (RB-388): each
strategy that passed, is on paper trial, or is among the best five of the weather now, with the
lines it holds at the last close, written whole as the one file the desk reads (`desk.tickets`).

A strategy holds the United States fund the board judged; the desk buys that kind's London twin
(`universe_parts.BROAD`), which a UK retail customer may hold, and refuses by name a twin it does
not trade. The holding is made by `judge_ticket`'s own decision, on the prices it reads. A strategy
no longer named here has lost its standing, so the desk sells what it holds. Prices that do not end
together leave the file as it was: the desk buys nothing on an old one. Nothing here sends."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from uuid import uuid4

from desk import tickets
from desk.command import ROOT
from desk.lines import Line
from desk.store import Bar
from lab import history_bars, judge_board, judge_ticket, judge_top, judge_trial
from lab.universe_parts import BROAD

Door = Callable[[Line], Sequence[Bar]]
TWIN = dict(BROAD.values())  #: a kind's United States fund -> its London one


def made(data: Path, door: Door) -> dict[str, object]:
    """The file's words: the last close every fund holds, and a row for each strategy in standing
    at it, a pass first, then a trial, then the weather's best, each once."""
    funds, sound = judge_board.funds(), judge_trial.sound(data)
    day = judge_ticket._last(door, funds)[0].day
    tiers = (judge_trial.passed(data), judge_trial.on_trial(data), judge_top.on_trial(data, day))
    tier_of: dict[str, str] = {}
    for tier, names in zip(tickets.TIERS, tiers, strict=True):
        tier_of |= {name: tier for name in names if name not in tier_of}
    rows = []
    for name, tier in tier_of.items():
        held = judge_ticket._decided(name, door, funds, day)
        lines = [TWIN[f.symbol] for f, weight in zip(funds, held, strict=True) if weight > 0]
        rows.append({"strategy": name, "tier": tier, "symbols": lines, "answer": sound[name]})
    return {"day": day.isoformat(), "tickets": rows}


def hand(data: Path, door: Door) -> dict[str, object]:
    """Write the file into the desk's root, whole and swapped in, so the desk never reads half."""
    words = made(data, door)
    path = data / ROOT / tickets.TICKETS_ON
    fresh = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    try:
        fresh.write_text(json.dumps(words), encoding="utf-8")
        fresh.replace(path)
    finally:
        fresh.unlink(missing_ok=True)
    return words


def main(data: Path, door: Door) -> int:
    """Hand the tickets over and say what was handed; 1, the file left as it was, when it cannot."""
    try:
        hand(data, door)
    except ValueError as why:
        sys.stdout.write(f"refused: no tickets handed over: {why}\n")
        return 1
    given = tickets.handed(data / ROOT)
    told = [f"{t.strategy} ({t.tier}): {', '.join(t.symbols) or 'nothing'}" for t in given.tickets]
    head = f"TICKETS handed to the desk on the close of {given.day}: {len(told)} strategies"
    sys.stdout.write("\n".join((head, *told)) + "\n")
    return 0


if __name__ == "__main__":
    home = Path(os.environ["KESTREL2_DATA"])
    raise SystemExit(main(home, history_bars.reader(home)))
