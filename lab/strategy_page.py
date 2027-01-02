"""strategy_page - ONE PAGE OF EVERY STRATEGY IN CODE, WITH WHERE IT STANDS (RB-1276).

`python -m lab.strategy_page` writes `strategies.md` beside the ladder's answers, under
KESTREL2_DATA. It reads the kept answers, the tickets, the stops, the paper ledger and the last
weather ranking; it judges nothing, asks no price and writes no other file."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter, deque
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import book, book_fills, ticket_answers
from desk.broker import Fill
from desk.command_names import ROOT
from desk.lines import TRADED
from desk.strategy import STRATEGIES
from lab import (
    card_board,
    death_watch,
    judge_board,
    judge_counted,
    judge_facts,
    judge_final,
    judge_results,
    judge_top,
    ladder_limits,
)
from lab.verdict_parts import _keep

PAGE = judge_results.RESULTS.with_name("strategies.md")


def _verdict(row: Mapping[str, Any] | None, ladder: judge_counted.Standing) -> str:
    """The last verdict and the rungs failed on, in the words and doubt of the ladder's table."""
    if row is None:
        return "not judged yet"
    failed = [judge_results._rung(n, a) for n, a in row["rungs"].items() if not a[0]]
    said = judge_results._verdict(row).upper()
    if doubt := judge_results._doubt(row, ladder):
        said = f"UNVALIDATED, answered {said} then: {doubt}"
    return (
        f"{said}; FAILED ON {', '.join(failed) or 'no rung'}" f"; judged {str(row['judged'])[:10]}"
    )


Pairs = list[tuple[Fill, Fill]]  #: the leg filled first, and the leg that closed it


def _matched(ledger: Sequence[Fill]) -> tuple[Pairs, list[Fill]]:
    """The traded lines' fills matched oldest first, as round_trips matches them, and the fill
    behind each lot still open; priced or not."""
    opened: dict[str, deque[tuple[Fill, int]]] = {}
    pairs: Pairs = []
    for fill in ledger:
        lots, left = opened.setdefault(fill.symbol, deque()), abs(fill.quantity)
        while left and lots and (lots[0][0].quantity > 0) is not (fill.quantity > 0):
            lot, shares = lots.popleft()
            if shares > left:
                lots.appendleft((lot, shares - left))
            left -= min(shares, left)
            pairs.append((lot, fill))
        if left:
            lots.append((fill, left))
    return pairs, [lot for lots in opened.values() for lot, _ in lots]


def _paper(root: Path, names: Sequence[str]) -> dict[str, str]:
    """Each name's paper result: a closed trade is its opener's, whoever closed it."""
    ledger = book.fills(root)
    known = {line.symbol for line in TRADED}
    pairs, still = _matched([f for f in ledger if f.symbol in known])
    order = {f.execution_id: at for at, f in enumerate(ledger)}
    made = [
        (min(t.buy, t.sell, key=lambda f: order[f.execution_id]), t.profit)
        for t in book_fills.round_trips(root, TRADED, strict=False)
    ]
    owed = set(book_fills._rate_owed(root, TRADED))
    said = {}
    for name in names:
        mine = {f.execution_id: f for f in ledger if death_watch.own(f.order_id, name)}
        if not mine:
            said[name] = "never traded on paper"
            continue
        profits = [profit for first, profit in made if first.execution_id in mine]
        count = f"{len(profits)} paper trade{'' if len(profits) == 1 else 's'} closed"
        if profits:
            count += f", {sum(profits, Decimal(0)):+,.2f} pounds after costs"
        parts = [count]
        unrated = [
            [leg for leg in pair if leg.execution_id in owed]
            for pair in pairs
            if pair[0].execution_id in mine
        ]
        if days := sorted({str(leg.day) for legs in unrated for leg in legs}):
            parts.append(
                f"{sum(map(bool, unrated))} more closed, left out: "
                f"no exchange rate kept for {', '.join(days)}"
            )
        if held := sorted({f.symbol for f in still if f.execution_id in mine}):
            parts.append(f"still holds {', '.join(held)}")
        if other := sorted({f.symbol for f in mine.values()} - known):
            parts.append(f"not counted, lines no longer traded: {', '.join(other)}")
        said[name] = "; ".join(parts)
    return said


def _ranking(data: Path) -> tuple[str, Mapping[str, Sequence[str]] | None]:
    """The weather at the last ranked close, and who was given a place in each kind."""
    rows: list[Any] = judge_final._rows(data / judge_top.TOP_KEPT)
    if not rows:
        return "Weather: not known (no ranking is kept).", None
    last = rows[-1]
    return f"Weather at the close of {last['day']}: {last['weather']}.", last["in"]


def _one_rule(tickets: Sequence[ticket_answers.Ticket]) -> list[str]:
    """The line naming each rule with more than one paper ticket; no line where none has."""
    held = Counter(judge_facts._base(ticket.strategy) for ticket in tickets)
    many = ", ".join(f"{rule} ({count})" for rule, count in sorted(held.items()) if count > 1)
    said = "One rule, more than one paper ticket, each judged as if it were the only one tried"
    return [f"{said}: {many}."] if many else []


def main(env: Mapping[str, str]) -> int:
    """Write the page; a kept file that cannot be read stops it, by name."""
    data = Path(env["KESTREL2_DATA"])
    answers = judge_results.newest(data)
    ladder = judge_counted.standing(data)
    handed = ticket_answers.handed(data / ROOT)
    held = {ticket.strategy for ticket in handed.tickets}
    file = data / ROOT / death_watch.DEATH_STOPS
    kept = file.read_text(encoding="utf-8") if file.exists() else "{}"  # bounded: a row a stop
    stops = json.loads(kept)
    code = {*judge_board.askable(), *card_board.names(), *STRATEGIES}
    names = sorted(code | set(answers))
    paper = _paper(data / ROOT, names)
    weather, places = _ranking(data)
    lines = []
    for name in names:
        state = "on a paper ticket" if ticket_answers.said(name) in held else "not on paper"
        if stop := stops.get(name):
            also = f", still {state}" if ticket_answers.said(name) in held else ""
            state = f"stopped on {stop['day']}: {stop['why']}{also}"
        gone = "" if name in code else " (no code has this name now)"
        fits = "not known"
        if places is not None:
            fits = ", ".join(kind for kind, placed in places.items() if name in placed) or "none"
        told = f"{state}; {_verdict(answers.get(name), ladder)}{gone}"
        lines.append(f"- {name}: {told}; {paper[name]}; best five in: {fits}")
    tickets = f"of the close of {handed.day}" if handed.day else "none written"
    head = [
        f"# {len(lines)} strategies, page made {datetime.now(UTC):%Y-%m-%d %H:%M} UTC",
        f"Paper tickets: {tickets}. {handed.no_buys}".rstrip(),
        *_one_rule(handed.tickets),
        weather,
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
