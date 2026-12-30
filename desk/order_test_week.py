"""order_test_week - WHAT HE IS TOLD EACH EVENING OF THE WEEK'S ORDER TESTS (RB-1115,
desk/running_say.py sends it): the parts of each market's day proven today, those no clean one
has proven this week, and the kinds of London line none has traded this week."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from desk import conformance_tape as tape
from desk import lines, messenger, venues

CITIES = {"london": "London", "us": "New York"}  #: each market, as this message names it


def tell(root: Path, now: datetime, post: messenger.Post) -> None:
    """Once a day, after every market trading today has shut: the thirds of each session a clean
    order test begun today reached, or none; and each with none begun in the last week (nothing
    said of the week with all proven); and the kinds of London line no clean one traded in the
    last week. Silent with no order test on record."""
    today = venues.uk_time(now).date()
    traded = [v for v in tape.MARKETS.values() if venues.sessions(v, today, today)]
    if not traded or any(now < venues.hours(v, today).auction for v in traded):
        return
    runs = root.parent / tape.RUNS_HOME
    if not (runs / tape.LEDGER).exists():
        return
    done = _named(tape.proven_today(runs, now)) or "none"
    words = f"🧪 Proven today by a clean order test: {done}."
    messenger.send(root, now, f"order-test-today {today}", words, post)
    if gaps := _named(tape.unproven(runs, now)):
        words = f"🧪 No clean order test in the last 7 days: {gaps}."
        messenger.send(root, now, f"order-test-week {today}", words, post)
    proven = tape.lines_proven(runs, now)
    london = [x for x in lines.LINES if x.venue == tape.MARKETS["london"]]
    traded_kinds = {_kind(x) for x in london if x.symbol in proven}
    kinds = dict.fromkeys(_kind(x) for x in london)
    if untried := ", ".join(kind for kind in kinds if kind not in traded_kinds):
        words = f"🧪 London line kinds not order-tested in the last 7 days: {untried}."
        messenger.send(root, now, f"order-test-kinds {today}", words, post)


def _kind(line: lines.Line) -> str:
    """The kind of a line, as his message names it."""
    if line.leverage > 1:
        return "geared"
    return "priced in dollars" if line.currency == "USD" else "plain"


def _named(parts: list[tuple[str, str]]) -> str:
    """The parts of the sessions, as his message names them."""
    return ", ".join(f"{CITIES[market]} {part}" for market, part in parts)
