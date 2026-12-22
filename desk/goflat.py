"""goflat - GO FLAT (R-RUNNER-162), a second kill level: a flag file halts all buying and cancels
the buys working (halt.stop, by "go flat", the operator's alone to lift), and each step then sells
every line held on an open venue through the one send path, each side's shares under its own name.
Taking the flag away resumes nothing: only the operator's lift does. Paper only."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from desk import book, halt, placing, venues
from desk.broker import Broker
from desk.halt import Halt, Stopped
from desk.lines import TRADED
from desk.orders import Refused, Sale, Settings

FLAG, BY = "GO_FLAT", "go flat"  #: the flag file, under the desk's folder; who calls the halt
UNKNOWN = "may have been sent; the broker is silent, so whether it took it is unknown"
DAYS = timedelta(days=9)  #: how far back the venue's calendar is asked for its session before


def called(root: Path) -> Halt | None:
    """The go-flat halt in force, or None."""
    return next((h for h in halt.in_force(root) if h.by == BY), None)


def state(root: Path) -> str | None:
    """'go flat since HH:MM' (UTC) while it is in force, else None."""
    return f"go flat since {h.at:%H:%M}" if (h := called(root)) else None


def step(root: Path, broker: Broker, room: Settings, now: datetime, sell: bool = True) -> list[str]:
    """One step: a flag calls the halt; then each line held on an open venue is sold. A line not
    sold is named; after two the broker is silent on, no more are asked."""
    if (root / FLAG).exists() and called(root) is None:
        halt.stop(root, broker, now, f"the {FLAG} flag appeared", BY)
    if called(root) is None or not sell:
        return []
    said, silent = [], 0
    for symbol, shares in sorted((s, n) for s, n in book.positions(root).items() if n):
        if silent < 2:
            try:
                told = _held(root, broker, room, now, symbol, shares)
                silent += any(UNKNOWN in t for t in told)  # a silent broker counts as one strike
                said += told
            except TimeoutError:  # before any sale went: asked again at the next step
                silent, said = silent + 1, said + [f"{symbol}: the broker was silent: asked again"]
        else:
            said.append(f"{symbol}: not asked, the broker is silent: asked again at the next step")
    return said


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
    except TimeoutError:  # silent after the send: told as gone when the broker holds the sale
        try:
            held = broker.report(sale.order_id)
        except TimeoutError:
            return f"{sale.order_id}: {UNKNOWN}"
        if held is None:
            raise
        return f"{sale.order_id}: sent and taken by the broker, which then went silent"
    return f"{sale.order_id}: {filled} of {sale.quantity} shares sold"
