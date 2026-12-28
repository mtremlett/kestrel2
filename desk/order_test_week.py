"""order_test_week - WHAT HE IS TOLD EACH EVENING OF THE WEEK'S ORDER TESTS (RB-1115,
desk/running_say.py sends it): the parts of each market's day no clean one has proven."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from desk import conformance_tape as tape
from desk import messenger, venues

CITIES = {"london": "London", "us": "New York"}  #: each market, as this message names it


def tell(root: Path, now: datetime, post: messenger.Post) -> None:
    """Once a day, after every market trading today has shut: each third of each session with
    no clean order test begun in the last week. Nothing with all proven, or none on record."""
    today = venues.uk_time(now).date()
    traded = [v for v in tape.MARKETS.values() if venues.sessions(v, today, today)]
    if not traded or any(now < venues.hours(v, today).auction for v in traded):
        return
    runs = root.parent / tape.RUNS_HOME
    if not (runs / tape.LEDGER).exists():
        return
    if parts := [f"{CITIES[market]} {part}" for market, part in tape.unproven(runs, now)]:
        words = f"🧪 No clean order test in the last 7 days: {', '.join(parts)}."
        messenger.send(root, now, f"order-test-week {today}", words, post)
