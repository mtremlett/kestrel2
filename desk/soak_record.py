"""soak_record - THE INTRADAY SOAK'S RECORD (RB-1125): each strategy that was given a fresh bar
to decide on in a day, with its bar span, once, so the soak is counted; and each market's span
whose bar was due and not there, told once after the close."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from desk import bar_rounds, intraday, messenger, venues
from desk.running_notes import VENUES, Desk

SOAK = "intraday_soak.csv"  #: the file at the desk's root
SOAK_LATE = "intraday_soak_late.csv"  #: beside it: each day's spans whose due bar was not there


def record(desk: Desk, venue: str, now: datetime) -> None:
    """Add a line for each rule given a fresh bar of the venue and not yet written for the day,
    and one for each span whose first bar is due and which no line of it holds the latest of; a
    shut market writes nothing. The bars are read after the venue's round, as of the step's
    moment, so a slow round never makes them stale."""
    if not bar_rounds._trading(desk, venue, now):
        return
    today = now.date().isoformat()
    ran, asked, fed = list[str](), set[intraday.Span](), set[intraday.Span]()
    for name, make in bar_rounds._rules(desk).items():
        span, lines = make().span, bar_rounds._lines(name, venue)
        if lines:
            asked.add(span)
        if bar_rounds._latest(desk, lines, span, now):
            fed.add(span)
            ran.append(f"{today},{name},{span.value}m")
    since = now - venues.hours(venue, now.date()).open
    late = [
        f"{today},{venue},{span.value}m"
        for span in sorted(asked - fed, key=lambda s: s.value)
        if timedelta(minutes=span.value) <= since
    ]
    _add(desk.root / SOAK, "day,strategy,span", ran)
    _add(desk.root / SOAK_LATE, "day,venue,span", late)


def _add(path: Path, header: str, rows: list[str]) -> None:
    """Write each row the file does not yet hold, under its header."""
    kept = set[str]()
    if path.exists():
        with path.open(encoding="utf-8") as lines:
            kept = {line.rstrip("\n") for line in lines}
    if added := [row for row in rows if row not in kept]:
        with path.open("a", encoding="utf-8") as out:
            out.writelines(f"{row}\n" for row in ([] if kept else [header]) + added)


def tell_late(root: Path, now: datetime, post: messenger.Post) -> None:
    """Told once when every market open today has shut: each market's spans whose bar was due
    and not there at some step. A day with every due bar in time says nothing."""
    today = venues.uk_time(now).date()
    opened = [v for v in VENUES if venues.sessions(v, today, today)]
    if not opened or any(now < venues.hours(v, today).auction for v in opened):
        return
    if not (root / SOAK_LATE).exists():
        return
    with (root / SOAK_LATE).open(encoding="utf-8") as lines:
        rows = [line.rstrip("\n").split(",") for line in lines]
    named = [
        f"{venues.SPOKEN[venue]} {', '.join(spans)}"
        for venue in VENUES
        if (spans := [span for day, at, span in rows if (day, at) == (today.isoformat(), venue)])
    ]
    if named:
        words = f"🧪 Machinery test, not evidence. Bars late or missing today: {'; '.join(named)}"
        messenger.send(root, now, f"soak late {today}", words, post)
