"""night_final - WHICH OF THE TICKETS' LINES ARE FINAL (RB-1215): every line the tickets and the
desk's rules read is looked at, whether or not the night asks for it, and one without its last
session's bar is named. No price is asked for here."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path

from desk import bars, venues
from desk.lines import LINES, STUDIED, Line
from lab import source_audit
from lab.universe_parts import BROAD

_OWN = {(ln.symbol, ln.venue): ln for ln in (*LINES, *STUDIED)}
_FUNDS = [key for us, london in BROAD.values() for key in ((us, "US"), (london, "LSE"))]
#: The lines the tickets and the desk's rules read: its own, those it studies for him, and the
#: ten broad funds with their London twins. The store reads a line by symbol and venue alone.
TICKET_LINES = _OWN | {
    (symbol, venue): Line(symbol, venue, "USD" if venue == "US" else "GBP", 1)
    for symbol, venue in _FUNDS
    if (symbol, venue) not in _OWN
}


def tickets(lines: Iterable[Line]) -> list[Line]:
    """Those of the night's lines the tickets and the desk's rules read."""
    return [ln for ln in lines if (ln.symbol, ln.venue) in TICKET_LINES]


def last_session(line: Line, day: date) -> date:
    """The last day the line's venue traded before day."""
    return venues.sessions(line.venue, day - timedelta(14), day - timedelta(1))[-1]


def _last_held(path: Path, day: date, line: Line) -> bool:
    try:
        held = bars.daily(path, line)
    except (LookupError, FileNotFoundError):  # a line never written holds nothing
        return False
    return any(bar.day == last_session(line, day) for bar in held)


def judged(
    path: Path,
    day: date,
    asked: list[Line],
    parked: set[Line],
    bad: set[tuple[str, str]],
    night: int,
) -> tuple[str, int]:
    """The night's final words, with the source check of `asked` alone, and how many lines they
    name. `asked`: the tickets' lines the night lists, of its `night` lines; `bad`: those whose
    copy with dividends was not kept."""
    late = [ln.symbol for ln in asked if ln in parked or not _last_held(path, day, ln)]
    late += [
        f"{ln.symbol} (its copy with dividends)"
        for ln in asked
        if (ln.symbol, ln.venue) in bad and ln.symbol not in late
    ]
    final = len(asked) - len(late)
    listed = {(ln.symbol, ln.venue) for ln in asked}
    late += [
        ln.symbol
        for key, ln in TICKET_LINES.items()
        if key not in listed and not _last_held(path, day, ln)
    ]
    said = f"tickets' lines final: {final} of {night} lines of the night"
    said += f"; not final: {', '.join(late)}" if late else ""
    checked = source_audit.audit(path, day, asked)[1]
    return f"{said}\nnight: the tickets' lines' source check: {checked}", len(late)
