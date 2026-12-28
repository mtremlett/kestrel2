"""soak_record - THE INTRADAY SOAK'S RECORD (RB-1125): each strategy that was given a fresh bar
to decide on in a day, with its bar span, once, so the soak is counted."""

from __future__ import annotations

from datetime import datetime

from desk import bar_rounds
from desk.running_notes import Desk

SOAK = "intraday_soak.csv"  #: the file at the desk's root


def record(desk: Desk, venue: str, now: datetime) -> None:
    """Add a line for each rule given a fresh bar of the venue and not yet written for the day;
    a shut market or no bar writes nothing. The bars are read after the venue's round, as of the
    step's moment, so a slow round never makes them stale."""
    if not bar_rounds._trading(desk, venue, now):
        return
    ran = [
        f"{now.date().isoformat()},{name},{make().span.value}m"
        for name, make in bar_rounds._rules(desk).items()
        if bar_rounds._latest(desk, bar_rounds._lines(name, venue), make().span, now)
    ]
    path = desk.root / SOAK
    kept = set[str]()
    if path.exists():
        with path.open(encoding="utf-8") as lines:
            kept = {line.rstrip("\n") for line in lines}
    if added := [line for line in ran if line not in kept]:
        with path.open("a", encoding="utf-8") as out:
            out.writelines(f"{line}\n" for line in ([] if kept else ["day,strategy,span"]) + added)
