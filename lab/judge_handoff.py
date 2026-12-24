"""judge_handoff - THE TICKETS HANDED TO THE DESK, `python -m lab.judge_handoff` (RB-388): each
strategy that passed, is on paper trial (`judge_trial`) or is among the best five of the weather
(`judge_top`), with the lines of its own ticket (`judge_ticket.make`) at the last
finished session, written whole as the one file the desk reads (`desk.tickets`).

A strategy holds the United States fund the board judged; the desk buys that kind's London twin
(`universe_parts.BROAD`), which a UK retail customer may hold, and refuses by name a twin it does
not trade. A strategy no longer named here has lost its standing, so the desk sells what it holds.
Prices a session behind, or a store that is locked (`judge_fresh.faults`), leave the file as it was:
the desk buys nothing on an old one. So it runs when the night's price refresh has ENDED, never at a
time of the clock. Nothing here sends."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Collection, Sequence
from datetime import UTC, datetime
from pathlib import Path

from desk import tickets
from desk.book_parts import rate
from desk.command import ROOT
from desk.lines import Line
from desk.orders import Refused
from desk.store import Bar
from lab import (
    card_board,
    judge_board,
    judge_catalogue,
    judge_fresh,
    judge_ticket,
    judge_top,
    judge_trial,
)
from lab.universe_parts import BROAD
from lab.verdict_parts import _keep

Door = Callable[[Line], Sequence[Bar]]
TWIN = dict(BROAD.values())  #: a kind's United States fund -> its London one


def _judged(name: str, whole: Collection[str]) -> str:
    """What the strategy was judged in, said on its ticket. THE ONE PLACE a strategy's London pound
    figure is to be asked before its ticket goes (`judge_traded.bought`, #6508): not yet in force,
    so every ticket says the board judged it in dollars only, and whether its last year is seen."""
    return tickets.DOLLARS + ("" if name in whole else "; last year not seen")


def made(data: Path, door: Door, now: datetime) -> dict[str, object]:
    """The file's words: the last finished session, and a row for each strategy in standing at it,
    a pass first, then a trial, then the weather's best, each once and each its own ticket's lines
    (`judge_ticket.make`, sized at the dollar the desk last kept). A HALT NEVER DELAYS A SALE
    (RB-387): under one, or a NO-GO, no ticket is made and the file says why, its lines there only
    so the desk sells what a strategy has left. A machinery test has none, nor has a faithful
    card's row, whose own funds no ticket reads yet: it stops no other strategy's.
    ValueError, by name, on prices not fresh or not whole, or a store that is locked."""
    if found := judge_fresh.faults(door, now):
        raise ValueError("; ".join(found))
    root, sound, funds = data / ROOT, judge_trial.sound(data), judge_board.funds()
    day = judge_ticket._last(door, funds)[0].day
    tiers = (judge_trial.passed(data), judge_trial.on_trial(data), judge_top.on_trial(data, day))
    tier_of, cards = dict[str, str](), card_board.names()
    for tier, names in zip(tickets.TIERS, tiers, strict=True):
        real = (n for n in names if n not in cards and not judge_catalogue.machinery_test(n))
        tier_of |= {name: tier for name in real if name not in tier_of}
    no_buys = next((why for name in tier_of if (why := judge_ticket._stopped(root, name))), "")
    rows, whole = [], judge_trial.seen_whole(data, judge_trial.last_years(data))
    for name, tier in tier_of.items():
        if no_buys:
            held = zip(funds, judge_ticket._decided(name, door, funds, day), strict=True)
            wanted = [fund for fund, weight in held if weight > 0]
        else:
            fx = rate(root, "USD", day)
            wanted = [buy.line for buy in judge_ticket.make(name, door, root, fx, data, now)]
        lines = [TWIN[line.symbol] for line in wanted]
        row = {"strategy": name, "tier": tier, "symbols": lines, "answer": sound[name]}
        rows.append(row | {"judged": _judged(name, whole)})
    return {"day": day.isoformat(), "no_buys": no_buys, "tickets": rows}


def hand(data: Path, door: Door, now: datetime) -> None:
    """Write the file into the desk's root, whole and swapped in, so the desk never reads half."""
    _keep(data / ROOT / tickets.TICKETS_ON, json.dumps(made(data, door, now)))


def main(data: Path, door: Door, now: datetime) -> int:
    """Hand the tickets over and say what was handed; 1, the file left as it was, when it cannot."""
    try:
        hand(data, door, now)
    except (ValueError, Refused) as why:
        sys.stdout.write(f"refused: no tickets handed over: {why}\n")
        return 1
    given = tickets.handed(data / ROOT)
    told = [
        f"{t.strategy} ({t.tier}, {t.judged}): {', '.join(t.symbols) or 'nothing'}"
        for t in given.tickets
    ]
    head = f"TICKETS handed to the desk on the close of {given.day}: {len(told)} strategies"
    told += [f"no buy of these goes: {given.no_buys}"] * bool(given.no_buys)
    sys.stdout.write("\n".join((head, *told)) + "\n")
    return 0


if __name__ == "__main__":
    home, at = Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)
    raise SystemExit(main(home, judge_fresh.reader(home, at), at))
