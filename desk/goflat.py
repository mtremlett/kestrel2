"""goflat - GO FLAT (R-RUNNER-162), a second kill level: a flag file halts all buying and cancels
the buys working (halt.stop, by "go flat", the operator's alone to lift), and each step then sells
every line held on an open venue through the one send path, each side's shares under its own name.
Taking the flag away resumes nothing: only the operator's lift does. Paper only."""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, clearance, halt, placing, venues
from desk.broker import Broker
from desk.halt import Halt, Stopped
from desk.lines import TRADED
from desk.orders import Refused, Sale, Settings

FLAG, BY = "GO_FLAT", "go flat"  #: the flag file, under the desk's folder; who calls the halt
FLAT_SAID = "GO_FLAT_SAID"  #: under the desk's folder: the moment of the halt flat was said for
UNKNOWN = "may have been sent; the broker is silent, so whether it took it is unknown"
DAYS = timedelta(days=9)  #: how far back the venue's calendar is asked for its session before


def called(root: Path) -> Halt | None:
    """The go-flat halt in force, or None."""
    return next((h for h in halt.in_force(root) if h.by == BY), None)


def state(root: Path) -> str | None:
    """'go flat since HH:MM' (UTC) while it is in force, else None."""
    return f"go flat since {h.at:%H:%M}" if (h := called(root)) else None


def step(root: Path, broker: Broker, room: Settings, now: datetime, sell: bool = True) -> list[str]:
    """One step: a flag calls the halt, each held line is sold; a line not sold is named."""
    if (root / FLAG).exists() and called(root) is None:
        halt.stop(root, broker, now, f"the {FLAG} flag appeared", BY)
    if (halt_ := called(root)) is None or not sell:
        return []
    held = sorted((s, n) for s, n in book.positions(root).items() if n)
    if not held:
        return _left(root, broker, halt_)
    said: list[str] = []
    for symbol, shares in held:
        if sum("silent" in t for t in said) < 2:  # the broker's silence: two strikes, no more asked
            try:
                said += _held(root, broker, room, now, symbol, shares)
            except TimeoutError:  # before any sale went: asked again at the next step
                said.append(f"{symbol}: the broker was silent: asked again")
        else:
            said.append(f"{symbol}: not asked, the broker is silent: asked again at the next step")
    return said


def _left(root: Path, broker: Broker, halt_: Halt) -> list[str]:
    """The book empty: what the broker still holds and the desk's stops resting, by line and
    shares, asked at every step, the order tests' own shares told apart (_apart); nothing else
    is flat, said once for the halt. Their ledger unread is never flat. Nothing is sent."""
    try:
        held = [(s, n) for s, n in broker.holdings() if n]
        stops = [(s, n, "under the desk's own stop") for s, n in broker.stops() if n]
    except (TimeoutError, ConnectionError):  # silence is not flat: asked again next step
        return ["the book is empty, the broker silent on what it holds: asked again"]
    theirs, unread = _theirs(root)
    apart = _apart(held, theirs)
    left = [(s, rest, "held") for s, n in held if (rest := n - apart.get(s, 0))] + stops
    own = "the order tests' own " + ", ".join(f"{s}: {n} shares" for s, n in apart.items())
    if left or unread:
        said = [f"{s}: {n} shares still at the broker, {w}: no order sent" for s, n, w in left]
        return [*said, *[f"set apart, {own}"] * bool(apart), *unread]
    moment = halt_.at.isoformat()
    kept = root / FLAT_SAID
    if kept.exists() and kept.read_text(encoding="utf-8") == moment:  # bounded: one moment
        return []
    kept.write_text(moment, encoding="utf-8")  #: overwritten whole: one halt's moment
    but = f"nothing but {own}," if apart else "nothing"
    return [f"the book is empty and the broker holds {but} and no stop of the desk's: flat"]


def _theirs(root: Path) -> tuple[dict[str, int], list[str]]:
    """The shares the order tests' own ledger says they hold (no ledger: none), and, when it
    cannot be read, the words that say so."""
    try:
        return book.positions(root.parent / clearance.BESIDE), []
    except (OSError, ValueError, ArithmeticError, csv.Error) as torn:  # told; the step goes on
        return {}, [f"the order tests' ledger was not read, so none is set apart: {torn}"]


def _apart(held: list[tuple[str, Decimal | int]], theirs: dict[str, int]) -> dict[str, int]:
    """The order tests' shares at the broker: only of a line it lists in one entry, held long, of
    at least as many as their ledger says; any other is named whole, never guessed at."""
    once = {s: n for s, n in held if sum(s == other for other, _ in held) == 1}
    return {s: mine for s, mine in theirs.items() if once.get(s, 0) >= mine}


def _held(
    root: Path, broker: Broker, room: Settings, now: datetime, symbol: str, shares: int
) -> list[str]:
    """What is said of one held line: sold, or why it was not (nothing when nothing is held)."""
    if shares < 0:
        return [f"{symbol}: held short {shares} shares: no order sent, left to the day's buy-back"]
    if (line := next((x for x in TRADED if x.symbol == symbol), None)) is None:
        return [f"{symbol}: {shares} shares held, not a traded line: not sold"]
    if not venues.open_at(line.venue, now):
        return [f"{symbol}: {shares} shares held on {venues.SPOKEN[line.venue]}, shut"]
    before = venues.sessions(line.venue, now.date() - DAYS, now.date())[-2]  # a sale's id date
    desk = f"{before:%Y%m%d}-goflat-{symbol}"
    held = {side: book.own(root, {symbol: shares}, side).get(symbol, 0) for side in book.Side}
    spent = {f.order_id for f in book.fills(root)}  #: a spent id is never sent again
    sales = {desk: shares}
    if sum(n > 0 for n in held.values()) > 1 or desk in spent:  # two sides, or a part-fill's rest
        sales = {
            (desk if s is book.Side.DESK else f"{before:%Y%m%d}-{s.value}_goflat-{symbol}"): n
            for s, n in held.items()
        }
    used = {o: sum(i.startswith(o) for i in spent) for o in sales}  # spent ids: next number
    return [
        _sold(root, broker, room, Sale(f"{o}-{used[o]}" if used[o] else o, line, n, session=before))
        for o, n in sales.items()
        if n
    ]


def _sold(root: Path, broker: Broker, room: Settings, sale: Sale) -> str:
    """What became of one sale."""
    try:
        filled = book.send(root, broker, sale, room).filled
    except (Stopped, Refused, placing.Unprotected) as refused:
        return str(refused)
    except book.Alarm:  # the send path's place went silent: its switch is on, the step goes on
        return f"{sale.order_id}: {UNKNOWN}"
    except TimeoutError:  # silent after the send: told as gone when the broker holds the sale
        try:
            held = broker.report(sale.order_id)
        except TimeoutError:
            return f"{sale.order_id}: {UNKNOWN}"
        if held is None:
            raise
        return f"{sale.order_id}: sent and taken by the broker, which then stopped answering"
    return f"{sale.order_id}: {filled} of {sale.quantity} shares sold"
