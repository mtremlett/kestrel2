"""judge_handoff - THE TICKETS HANDED TO THE DESK, `python -m lab.judge_handoff` (RB-388): each
strategy that passed, is on paper trial (`judge_trial`) or is among the best five of the weather
(`judge_top`), with the lines of its own ticket (`judge_ticket.make`) at the last
finished session, written whole as the one file the desk reads (`desk.tickets`).

A strategy holds the United States fund the board judged; the desk buys that kind's London twin
(`universe_parts.BROAD`), which a UK retail customer may hold, and refuses by name a twin it does
not trade. A strategy no longer named here has lost its standing, so the desk sells what it holds.
Prices a session behind, or a store that is locked (`judge_fresh.faults`), leave the file as it was:
the desk buys nothing on an old one. So it runs when the night's price refresh has ENDED, never at a
time of the clock. Nothing here sends.

A faithful card's row (RB-646) is handed over after the rest with what is its own: its fill, and
its part of the capital on each London line. One refused is named, and stops no other strategy's."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import tickets
from desk.book_parts import rate
from desk.command import ROOT
from desk.lines import Line
from desk.orders import Refused
from desk.store import Bar
from lab import (
    card_board,
    judge_bench,
    judge_board,
    judge_catalogue,
    judge_fresh,
    judge_ticket,
    judge_top,
    judge_trial,
)
from lab.ladder_parts import PROXIES
from lab.universe_parts import BROAD
from lab.verdict_parts import _keep

Door = Callable[[Line], Sequence[Bar]]
#: a United States fund -> its London one: each kind's, and the S&P 500's
TWIN = dict(BROAD.values()) | {us: london for london, us in PROXIES.items()}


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
    so the desk sells what a strategy has left. A machinery test has none; a faithful card's row
    comes last (`_cards`), and each refused is named beside.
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
    asked = sorted(n for n in cards & sound.keys() if sound[n]["verdict"] in judge_ticket.STANDS)
    each = (*tier_of, *asked)
    no_buys = next((why for name in each if (why := judge_ticket._stopped(root, name))), "")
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
    pounds = rate(root, "USD", day) if asked and not no_buys else None
    own, refused = _cards(data, door, now, {name: sound[name] for name in asked}, pounds)
    said: dict[str, object] = {"day": day.isoformat(), "no_buys": no_buys, "tickets": rows + own}
    return said | ({"refused": refused} if refused else {})


def _cards(
    data: Path, door: Door, now: datetime, answers: Mapping[str, Any], fx: Decimal | None
) -> tuple[list[dict[str, object]], list[str]]:
    """A row a card's row in standing, each with what is its own, and why each other has none. One
    whose prices are late keeps the lines it was last handed, with no part of the capital: nothing
    of it is sold for want of a price, nor bought. No buy is made with no `fx`."""
    rows, refused = list[dict[str, object]](), list[str]()
    for name, answer in answers.items():
        own: dict[str, object] = {"fill": "", "parts": {}}
        try:
            got = judge_ticket.card(name, door, data, now)
            if strange := [f.symbol for f, _, _ in got.parts if f.symbol not in TWIN]:
                raise ValueError(f"{name}: no London fund on file stands for {', '.join(strange)}")
            if fx is not None:
                judge_ticket.card_buys(name, got, data / ROOT, fx)
        except judge_ticket.Late as why:
            refused.append(str(why))
            if not (lines := _last_handed(data / ROOT, name)):
                continue
            tier, judged = tickets.TIERS[1], tickets.DOLLARS
        except (ValueError, Refused) as why:
            refused.append(str(why))
            continue
        else:
            parts = {TWIN[fund.symbol]: str(part) for fund, _, part in got.parts}
            own, lines = {"fill": got.fill, "parts": parts}, list(parts)
            tier = tickets.TIERS[not got.whole]
            judged = _judged(name, (name,) if got.whole else ())
        judged += "" if tier == tickets.TIERS[0] else f"; {judge_bench.BENCH_LABEL}"
        row = {"strategy": name, "tier": tier, "symbols": lines, "answer": answer}
        rows.append(row | {"judged": judged, "own": own})
    return rows, refused


def _last_handed(root: Path, name: str) -> list[str]:
    """The lines the file there now names for a card; none when it cannot be read."""
    try:
        given = tickets.handed(root).tickets
    except ValueError:  # reason: a file no one can read hands the desk nothing either
        return []
    return [line for t in given if t.strategy == tickets.said(name) for line in t.symbols]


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
    kept = json.loads((data / ROOT / tickets.TICKETS_ON).read_text("utf-8"))  # bounded: a row each
    told += [f"refused: {why}" for why in kept.get("refused", ())]
    told += [f"no buy of these goes: {given.no_buys}"] * bool(given.no_buys)
    sys.stdout.write("\n".join((head, *told)) + "\n")
    return 0


if __name__ == "__main__":
    home, at = Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)
    raise SystemExit(main(home, judge_fresh.reader(home, at), at))
