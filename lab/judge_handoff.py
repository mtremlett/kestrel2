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
from datetime import UTC, date, datetime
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
    judge_counted,
    judge_fresh,
    judge_results,
    judge_ticket,
    judge_top,
    judge_trial,
    kill_board,
)
from lab.judge_final import Verdict
from lab.judge_kept import Store
from lab.universe_parts import BROAD
from lab.verdict_parts import _keep

Door = Callable[[Line], Sequence[Bar]]
TWIN = dict(BROAD.values())  #: a kind's United States fund -> its London one


def _judged(name: str, whole: Collection[str]) -> str:
    """What the strategy was judged in, said on its ticket. THE ONE PLACE a strategy's London pound
    figure is to be asked before its ticket goes (`judge_traded.bought`, #6508): not yet in force,
    so every ticket says the board judged it in dollars only, and whether its last year is seen."""
    return tickets.DOLLARS + ("" if name in whole else "; last year not seen")


def _unkept(root: Path, name: str, day: date) -> str:
    """Why the strategy's own four death lines do not yet clear it for a ticket on `day`: none
    kept for it (another's do not count), or any of its lines written on or after the day."""
    board = kill_board.kept(root, name)
    if board is None:
        return "no death lines kept for it"
    lines = (board.fall, board.cost, board.turnover, board.index)
    if (last := max(line.written for line in lines)) >= day:
        return f"death lines written {last}, not before {day}"
    return ""


def made(data: Path, door: Door, now: datetime) -> tuple[dict[str, object], list[str]]:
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
    out = {n: why for n in tier_of if (why := _unkept(root, n, day))}
    tier_of = {n: t for n, t in tier_of.items() if n not in out}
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
    return {"day": day.isoformat(), "no_buys": no_buys, "tickets": rows}, [
        f"{name}: no ticket, {why}" for name, why in out.items()
    ]


def ask_again(data: Path, door: Door, now: datetime) -> list[str]:
    """Each strategy whose newest answer is a paper trial or a pass given by an older ladder is
    asked again, alone, through the board's one door and kept by its one writer (RB-787): the new
    answer alone decides its ticket. Every kind is asked (RB-853), a named strategy, a month-end
    form, a faithful card's row and a machinery test alike, never passed over in silence; those
    whose asking fails, or keeps no answer of this ladder (a card not yet held, a rule unfed), are
    named with the board's words, and stop no other."""
    now_ladder = judge_counted.standing(data)
    if not now_ladder.proven:
        return []
    ours = tuple(v.value for v in (Verdict.PAPER_TRIAL, Verdict.PASSED))
    old = [
        name
        for name, row in judge_results.newest(data).items()
        if row["verdict"] in ours and row.get("ladder") != now_ladder.ladder
    ]
    failed, said = [], dict[str, str]()
    for name in old:
        try:
            said[name] = "; ".join(
                judge_board.command(
                    door, now.date(), store=Store(data / "judge_kept"), only=name, keep=data
                )
            )
        except (judge_board.Refused, ValueError) as why:
            failed.append(f"{name}: asked again and not answered: {why}")
    newest = judge_results.newest(data)
    stale = (n for n in said if newest[n].get("ladder") != now_ladder.ladder)
    return failed + [f"{name}: asked again, no new answer kept: {said[name]}" for name in stale]


def hand(data: Path, door: Door, now: datetime) -> list[str]:
    """Ask again the strategies of an older ladder, then write the file into the desk's root, whole
    and swapped in, so the desk never reads half. What could not be asked again is returned."""
    failed = ask_again(data, door, now)
    file, left_out = made(data, door, now)
    _keep(data / ROOT / tickets.TICKETS_ON, json.dumps(file))
    return failed + left_out


def main(data: Path, door: Door, now: datetime) -> int:
    """Hand the tickets over and say what was handed; 1, the file left as it was, when it cannot."""
    try:
        failed = hand(data, door, now)
    except (ValueError, Refused) as why:
        sys.stdout.write(f"refused: no tickets handed over: {why}\n")
        return 1
    given = tickets.handed(data / ROOT)
    told = [
        f"{t.strategy} ({t.tier}, {t.judged}): {', '.join(t.symbols) or 'nothing'}"
        for t in given.tickets
    ]
    head = f"TICKETS handed to the desk on the close of {given.day}: {len(told)} strategies"
    told += failed
    told += [f"no buy of these goes: {given.no_buys}"] * bool(given.no_buys)
    sys.stdout.write("\n".join((head, *told)) + "\n")
    return 0


if __name__ == "__main__":
    home, at = Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)
    raise SystemExit(main(home, judge_fresh.reader(home, at), at))
