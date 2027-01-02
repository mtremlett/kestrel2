"""wiring_tickets - PAPER TICKETS THAT TEST THE DESK AND PROVE NOTHING (O982, RB-1335),
`python -m lab.wiring_tickets`: while the ladder is being proved, the strategies whose last kept
answer put them on paper trade on, one share a line, so that a trade's whole life is practised.

NO RUNG IS ASKED: each answer is read as it was kept, whatever ladder gave it, and what a strategy
holds is decided anew by the ticket's own code (`judge_ticket.wanted`). Every ticket is marked: its
tier is `tickets.WIRING_TEST` and its orders are in a name of their own (`tickets.WIRING`), so its
fills are no strategy's paper account and no fill of the pot's kept cost. Each line is given to one
strategy, held `WIRING_SESSIONS` sessions and then no longer named, so the desk sells it: buy, hold,
the stop under it and sale are all met within a week. What an earlier ticket holds is kept while its
strategy wants it, and none of it is added to.

WHAT STANDS, as on the hand-off (`judge_handoff`): prices fresh and whole, a halt or a NO-GO, a jump
nobody checked, a strategy's death lines and its stop for good; and a wiring test's own fills are
held to its strategy's fall line at one share. The desk's own gate, stops and limits meet every
order. A card is left out: its row is decided only under an answer of the ladder as it is now.

IT ENDS BY ITSELF: once the ladder is counted, its attack tests are whole, and it has put a strategy
on paper, this writes nothing and the hand-off's file stands alone."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path
from typing import Any

from desk import book, tickets, venues
from desk.command import ROOT
from desk.day_send import _holders
from desk.lines import TRADED
from desk.orders import Refused
from lab import (
    batch,
    card_board,
    death_watch,
    judge_board,
    judge_catalogue,
    judge_counted,
    judge_final,
    judge_fresh,
    judge_handoff,
    judge_results,
    judge_ticket,
    judge_trial,
)
from lab.judge_final import Verdict
from lab.judge_holdings import AT_MONTH_ENDS_TAIL
from lab.verdict_parts import _keep

WIRING_SESSIONS = 3  #: sessions a wiring test holds a line, the day it was bought among them
WIRING_STOPS = "wiring_stops.json"  #: in the desk's root: each one past its fall line, and why
WIRING_SAID = "WIRING TEST: no proof of any strategy, on its last kept answer, of "
Answers = Mapping[str, Mapping[str, Any]]


@dataclass
class Night:
    """What one writing of the file reads, and why each strategy left out was."""

    data: Path
    door: judge_fresh.Door
    now: datetime
    day: date  #: the last finished session, whose close decides
    out: dict[str, str] = field(default_factory=dict)

    @property
    def root(self) -> Path:
        """The desk's own folder."""
        return self.data / ROOT


def ended(data: Path) -> bool:
    """Whether the ladder is proved and has put a strategy on paper: real tickets can be made."""
    given = (*judge_trial.passed(data), *judge_trial.on_trial(data))
    return bool(given) and judge_counted.standing(data).validated


def _standing(night: Night, answers: Answers) -> list[str]:
    """The strategies whose last kept answer is a pass or a paper trial, the best by luck's figure
    first, no more than the trials run at once; each other such one is named with why."""
    on_paper = (Verdict.PASSED.value, Verdict.PAPER_TRIAL.value)
    names = [n for n, row in answers.items() if row["verdict"] in on_paper]
    for name in names:
        if judge_catalogue.machinery_test(name) or name.endswith(AT_MONTH_ENDS_TAIL):
            night.out[name] = "it has no paper standing"
        elif name in card_board.names():
            night.out[name] = "a card waits for an answer of the ladder as it is now"
        elif why := judge_handoff._unkept(night.root, name, night.day):
            night.out[name] = why
    luck = {n: float(answers[n]["rungs"][judge_final.LUCK][1] or 0.0) for n in names}
    best = sorted((n for n in names if n not in night.out), key=lambda n: -luck[n])
    return best[: judge_trial.MOST_TRIALS]


def _broken(night: Night, name: str) -> list[str]:
    """The fall line a wiring test's own fills broke, its strategy's at one share, made first where
    there is none yet. Raises why it cannot be asked."""
    judge_handoff._ticket(night.root, name, night.door, night.now.date(), night.day, {})
    fills = death_watch.filled(night.root, tickets.WIRING + name)
    if not fills:
        return []
    return death_watch._against(night.root, name, fills, night.door)[0] or []


def _watched(night: Night, names: Iterable[str]) -> list[str]:
    """The names not stopped for good, by their own death lines or by the wiring test's fall. One
    whose fall line cannot be made, or whose account cannot be read, is told in `out` and buys
    nothing."""
    names, file = list(names), night.root / WIRING_STOPS
    stops, unread, doubted = death_watch.stopped(night.root, names, night.door, night.day)
    kept = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}  # bounded: a stop
    for name in (n for n in names if n not in stops and n not in kept):
        got = batch.attempt(partial(_broken, night, name))
        if isinstance(got, Exception):
            unread[name] = f"its fall line cannot be asked: {got}"
        elif got:
            kept[name] = f"stopped on {night.day}: {'; '.join(got)}"
            _keep(file, json.dumps(kept, indent=1))
    night.out |= doubted | unread | {n: w for n, w in (stops | kept).items() if n in names}
    return [n for n in names if n not in stops and n not in kept]


def _allotted(
    wants: Mapping[str, list[str]], mine: Mapping[str, list[str]], taken: Iterable[str]
) -> dict[str, list[str]]:
    """Each strategy's lines: those it holds, then the free ones it wants, a line to one strategy
    and a strategy in its turn, so that as many strategies as can be trade."""
    given, gone = {name: list(mine.get(name, [])) for name in wants}, set(taken)
    while True:
        before = len(gone)
        for name, symbols in wants.items():
            if free := next((s for s in symbols if s not in gone), None):
                given[name].append(free)
                gone.add(free)
        if len(gone) == before:
            return given


def made(data: Path, door: judge_fresh.Door, now: datetime) -> tuple[dict[str, Any], Night]:
    """The file's words and the night they were made on. ValueError, by name, on prices not fresh
    or not whole, or a strategy whose lines cannot be told: the file is then left as it was."""
    if found := judge_fresh.faults(door, now):
        raise ValueError("; ".join(found))
    night = Night(data, door, now, judge_ticket._last(door, judge_board.funds())[0].day)
    answers = judge_results.newest(data)
    names = _watched(night, _standing(night, answers))
    no_buys = next((why for n in names if (why := judge_ticket._stopped(night.root, n))), "")
    wants, held_back = dict[str, list[str]](), set(names) & set(night.out)
    for name in names:
        waits = judge_ticket.doubt(name, door)
        lines = [
            judge_ticket.TWIN[f.symbol] for f, *_ in judge_ticket.wanted(name, door, data, now)
        ]
        wants[name] = list(dict.fromkeys((*lines, *waits.kept)))
        if waits.why:
            held_back.add(name)
            night.out[name] = waits.why
    holders = _holders(night.root, book.Side.INC)
    venue = {line.symbol: line.venue for line in TRADED}
    rows = list[dict[str, Any]]()
    mine = dict[str, list[str]]()
    for name in names:
        said = tickets.FRONT + tickets.said(name)
        own = [s for s in wants[name] if holders.get(s, ("",))[0] == said]
        if own:  #: an earlier ticket's: held while wanted, never added to
            rows.append(_row(name, _tier(answers[name]), own, answers[name]) | _late(night))
        test = tickets.FRONT + tickets.WIRING + tickets.said(name)
        mine[name] = [
            s
            for s in wants[name]
            if holders.get(s, ("",))[0] == test
            and len(venues.sessions(venue[s], holders[s][1], night.day)) < WIRING_SESSIONS
        ]
    rows += _as_handed(night, holders)
    buyers = {  #: a line the desk does not trade would be refused, its turn lost
        name: [] if name in held_back else [s for s in lines if s in venue]
        for name, lines in wants.items()
    }
    for name, lines in _allotted(buyers, mine, holders).items():
        late = _late(night) if name in held_back else {}
        row = _row(tickets.WIRING + name, tickets.WIRING_TEST, lines, answers[name])
        rows += [row | late] if lines else []
    return {"day": night.day.isoformat(), "no_buys": no_buys, "tickets": rows}, night


def _tier(answer: Mapping[str, Any]) -> str:
    passed, trial, _ = tickets.TIERS
    return passed if answer["verdict"] == Verdict.PASSED.value else trial


def _late(night: Night) -> dict[str, str]:
    """The mark of lines held and not bought."""
    return {"late": night.day.isoformat()}


def _row(name: str, tier: str, symbols: list[str], answer: Mapping[str, Any]) -> dict[str, Any]:
    judged = f"{tickets.DOLLARS}; {WIRING_SAID}{answer['judged']}"
    return {"strategy": name, "tier": tier, "symbols": symbols, "answer": answer, "judged": judged}


def _as_handed(night: Night, holders: Mapping[str, tuple[str, date]]) -> list[dict[str, Any]]:
    """The file before's tickets of each card, its lines still held, as they were: what it wants now
    cannot be told here, so nothing of it is bought and nothing sold on a guess."""
    file = night.root / tickets.TICKETS_ON
    if not file.exists():
        return []
    given = json.loads(file.read_text(encoding="utf-8"))  # bounded: a row a strategy
    rows = []
    for row in given["tickets"]:
        front = tickets.FRONT + tickets.said(row["strategy"])
        lines = [s for s in row["symbols"] if holders.get(s, ("",))[0] == front]
        if lines and row["strategy"] in card_board.names():
            rows.append({"late": given["day"], **row, "symbols": lines})
    return rows


def main(data: Path, door: judge_fresh.Door, now: datetime) -> int:
    """Write the file and say what it names; 1, the file left as it was, when it cannot."""
    if ended(data):
        sys.stdout.write("wiring test ended: the ladder is proved, its hand-off writes the file\n")
        return 0
    try:
        file, night = made(data, door, now)
    except (ValueError, Refused) as why:
        sys.stdout.write(f"refused: no wiring tickets written: {why}\n")
        return 1
    _keep(night.root / tickets.TICKETS_ON, json.dumps(file))
    told = [f"WIRING TEST tickets on the close of {night.day}, one share a line, no proof:"]
    for one in tickets.handed(night.root).tickets:
        held = " (held, none bought)" if one.late else ""
        told.append(f"{one.strategy} ({one.tier}): {', '.join(one.symbols)}{held}")
    told += [f"{name}: {why}" for name, why in night.out.items()]
    told += [f"no buy of these goes: {file['no_buys']}"] * bool(file["no_buys"])
    sys.stdout.write("\n".join(told) + "\n")
    return 0


if __name__ == "__main__":
    home, at = Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)
    raise SystemExit(main(home, judge_fresh.reader(home, at), at))
