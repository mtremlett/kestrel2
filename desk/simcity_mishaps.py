"""simcity_mishaps - the mishaps SimCity does to a desk's morning: shares behind its back, every
line opening at its low, the kill switch pulled. desk.simcity_night gives them to desk.simcity."""

from __future__ import annotations

from contextlib import redirect_stdout, suppress
from dataclasses import replace
from datetime import UTC, date, datetime, time
from decimal import Decimal
from io import StringIO
from typing import TYPE_CHECKING

from desk import book, kill, orders
from desk.lines import Line

if TYPE_CHECKING:
    from desk.simcity import _Life


def _behind(life: _Life, on: date) -> None:
    """Shares the desk did not buy are at the broker before the day: the seed's number of them,
    on any line the world has begun, the desk's own among them: a sale of them leaves the desk's
    stop on its own shares, as IBKR does (R-MONEY-50). The desk sells them, or names them."""
    symbol = life.rng.choice(life.begun(on)).symbol
    life.pretend.inject(symbol, life.rng.randint(1, 50))
    record = life.live(on)
    stranger = f"{on:%Y%m%d}-stranger-{symbol}"
    mine = [f.quantity for f in book.fills(life.desk) if f.order_id == stranger]
    sold = (bool(mine) and sum(mine) == 0) or symbol in record.mismatches
    life.promise("a position the desk did not make is sold or named", sold)


def _gapped(life: _Life, on: date) -> bool:
    """Every line opens at the day's low; the stop under each buy it fills is then moved under
    that fill, never left where the close put it. False when no buy filled: still owed."""
    life.market = {
        x: tuple(replace(b, open=b.low) if b.day == on else b for b in bars)
        for x, bars in life.market.items()
    }
    life.pretend.reopen(on, life.market)
    life.live(on)
    lines = {x.symbol: x for x in life.market}
    paid = {f.symbol: f.price for f in book.fills(life.desk) if f.quantity > 0 and f.day == on}
    due = {s: orders.stop_under(lines[s], p) for s, p in paid.items()}
    rests = {s: level for s, (_, level) in life.pretend.resting_stops().items()}
    fits = all(rests[s] == due[s] for s in rests & due.keys())
    life.promise("a stop rests where its fill puts it", fits)
    shares = book.positions(life.desk)  #: what is held, bought on the gap day or before it
    held = {f.symbol: f for f in book.fills(life.desk) if f.quantity > 0 and f.symbol in shares}
    low = {x.symbol: b.low for x, bars in life.market.items() for b in bars if b.day == on}
    fx = {x.symbol: life.rates[x.currency] for x in life.market}
    gone = [
        s
        for s, f in held.items()
        if s in low
        and _past_the_limit(lines[s], f.price, min(f.quantity, shares[s]), low[s], fx[s], life.room)
    ]
    life.promise("a gap down to the low leaves a stop's loss inside the gap limit", not gone)
    return bool(held)


def _past_the_limit(
    line: Line, bought: Decimal, shares: int, low: Decimal, fx: Decimal, room: orders.Settings
) -> bool:
    """Whether shares bought at `bought`, their stop under it, lose past the gap limit when the
    day opens at `low`: the sale is at the stop, or at the low where that jumps it (STP-10)."""
    order = orders.Order("gap", line, shares, bought, fx, orders.stop_under(line, bought))
    return orders.gapped(order, min(low, order.stop), room)


def _killed(life: _Life, on: date) -> None:
    """The switch is pulled before the day and released after its record; then the drill."""
    at, reached = datetime.combine(on, time(7), UTC), life.pretend.submitted()
    said = kill.pull(life.desk, life.pretend, at, "SimCity pulls it for a day")
    life.live(on)
    quiet = life.pretend.submitted() == reached and "KILL SWITCH ON" in said.words()
    life.promise("with the kill switch on nothing reaches the broker, and the desk says so", quiet)
    with redirect_stdout(StringIO()) as told:  #: released as he does: his typed command
        typed = kill.main([str(life.desk), "release", "SimCity releases it"], lambda: at)
    off = typed == 0 and "SimCity releases it" in told.getvalue() and not book.killed(life.desk)
    life.promise("his typed release turns the switch off and says so in his words", off)
    with suppress(kill.Failed):  #: a drill that failed is not on the record: said below
        kill.drill(life.desk, at)
    life.promise("the kill switch's drill is on the record", kill.drilled(life.desk, on))
