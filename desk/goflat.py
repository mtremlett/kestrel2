"""goflat - GO FLAT (R-RUNNER-162), a second kill level: a flag file in the desk's folder
halts all buying and cancels the buys working (halt.stop, by "go flat", the operator's alone
to lift), and each step then
sells every line held, on a venue that is open, through the one send path and its gate. Taking
the flag away resumes nothing: only the operator's lift of that halt does. Paper only."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from desk import book, halt, placing, venues
from desk.broker import Broker
from desk.halt import Halt, Stopped
from desk.lines import TRADED, Line
from desk.orders import Refused, Sale, Settings
from desk.running_notes import VENUES

FLAG, BY = "GO_FLAT", "go flat"  #: the flag file, under the desk's folder; who calls the halt
DAYS = timedelta(days=9)  #: how far back the venue's calendar is asked for its session before


def called(root: Path) -> Halt | None:
    """The go-flat halt in force, or None."""
    return next((h for h in halt.in_force(root) if h.by == BY), None)


def state(root: Path) -> str | None:
    """'go flat since HH:MM' (UTC) while it is in force, else None."""
    return f"go flat since {h.at:%H:%M}" if (h := called(root)) else None


def _before(venue: str, today: date) -> date:
    """The venue's session before today, the date a sale's id carries."""
    return venues.sessions(venue, today - DAYS, today)[-2:][0]


def step(root: Path, broker: Broker, room: Settings, now: datetime) -> list[str]:
    """One step: a flag with no go-flat halt calls one; while one is in force a sale of all
    that is held goes for every line whose venue is open. Each answer is a line of words; a line
    that cannot be sold (refused, unprotected, no longer traded) is named, the rest still sold."""
    if (root / FLAG).exists() and called(root) is None:
        halt.stop(root, broker, now, f"the {FLAG} flag appeared", BY)
    if called(root) is None:
        return []
    lines, said = {line.symbol: line for line in TRADED}, []
    for symbol, shares in sorted(book.positions(root).items()):  # each line its own turn
        if words := _held(root, broker, room, now, lines.get(symbol), symbol, shares):
            said.append(words)
    return said


def _held(
    root: Path,
    broker: Broker,
    room: Settings,
    now: datetime,
    line: Line | None,
    symbol: str,
    shares: int,
) -> str | None:
    """What is said of one held line: sold, or why it was not (None when nothing is held)."""
    if shares < 0:
        return f"{symbol}: held short {shares} shares: no order sent, left to the day's buy-back"
    if shares == 0:
        return None
    if line is None:
        return f"{symbol}: {shares} shares held, not a traded line: not sold"
    if not venues.open_at(line.venue, now):
        return (
            f"{symbol}: {shares} shares held on {VENUES[line.venue]}, a market that is shut: "
            "sold at its next open, no order sent"
        )
    before = _before(line.venue, now.date())
    sale = Sale(f"{before:%Y%m%d}-goflat-{symbol}", line, shares, session=before)
    try:
        return (
            f"{sale.order_id}: {book.send(root, broker, sale, room).filled} of {shares} shares sold"
        )
    except (Stopped, Refused, placing.Unprotected) as refused:
        return str(refused)
