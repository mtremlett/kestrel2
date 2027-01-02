"""order_test_week - WHAT HE IS TOLD EACH EVENING OF THE WEEK'S ORDER TESTS (RB-1115)."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from desk import conformance_tape as tape
from desk import lines, messenger, venues

CITIES = {"london": "London", "us": "New York"}  #: each market, as this message names it


def tell(root: Path, now: datetime, post: messenger.Post) -> None:
    """Once a day after the shut: what clean order tests proved, and not; silent with none kept."""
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
    if any(runs.glob("*-*.csv")) and (gaps := _unproven_kinds(runs, now)):
        words = f"🧪 Order kinds not proven by a clean order test in the last 7 days: {gaps}."
        messenger.send(root, now, f"order-test-order-kinds {today}", words, post)
    london = [x for x in lines.LINES if x.venue == tape.MARKETS["london"]]
    traded_kinds = {_kind(x) for x in london if x.symbol in tape.lines_proven(runs, now)}
    kinds = dict.fromkeys(_kind(x) for x in london)
    if untried := ", ".join(kind for kind in kinds if kind not in traded_kinds):
        words = f"🧪 London line kinds not order-tested in the last 7 days: {untried}."
        messenger.send(root, now, f"order-test-kinds {today}", words, post)


def _unproven_kinds(runs: Path, now: datetime) -> str:
    """The order kinds no clean run (its tape `trades-`) of the last week ran and passed."""
    from desk import conformance_parts as parts  # imports the command, which imports this

    kinds = {parts.UNFILLED_LIMIT: "a cancelled order", parts.RESTORED: "a stop put back"}
    not_passed = (parts.FAILED, parts.UNTRIED, parts.SKIPPED, parts.NO_FILL, parts.NO_FILL_UNTRIED)
    tapes = (t.read_text("utf-8").splitlines() for t in runs.glob("trades-*.csv"))  # bounded: a run
    rows = (row for text in tapes for row in csv.DictReader(text))
    week = (r for r in rows if now - datetime.fromisoformat(r["at"]) < tape.PROVEN_FOR)
    done = {r["step"] for r in week if not r["real"].startswith(not_passed)}
    return ", ".join(said for step, said in kinds.items() if step not in done)


def _kind(line: lines.Line) -> str:
    """The kind of a line, as his message names it."""
    if line.leverage > 1:
        return "geared"
    return "priced in dollars" if line.currency == "USD" else "plain"


def _named(parts: list[tuple[str, str]]) -> str:
    """The parts of the sessions, as his message names them."""
    return ", ".join(f"{CITIES[market]} {part}" for market, part in parts)
