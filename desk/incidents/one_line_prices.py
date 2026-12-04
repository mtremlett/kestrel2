"""incident one_line_prices: one line's prices fail on a night (no bar, no rate), and the desk
names that line once on the morning's list while every other line trades its round (his 4 Dec,
O250 (A)). A price of 0, below 0 or tenfold waits: the day dies on it (desk/day.py)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING

from desk import book, halt, venues
from desk.lines import YARDSTICK, Line
from desk.store_parts import upto

if TYPE_CHECKING:
    from desk.simcity import _Life

ONE_LINE = "a line whose prices fail is named once and every other line trades its round"
NO_BAR = "a line with no bar this round is named once and every other line trades"
NO_RATE = "a line whose currency has no rate is named once and every other line trades"


def _line(life: _Life, on: date) -> Line | None:
    """A sterling line to hurt: not the yardstick, its venue in session, a bar before the day
    (so the one removed is the day's own)."""
    return next(
        (
            x
            for x in life.begun(on)
            if x != YARDSTICK
            and x.currency == "GBP"
            and venues.sessions(x.venue, on, on)
            and upto(life.market[x], on - timedelta(days=1)) > 0
        ),
        None,
    )


def _lived(life: _Life, on: date, promise: str, named: set[Line]) -> None:
    """The day lived: promised that its round was sent with none refused, and the morning's list
    names each line of `named` once, and no other line that its venue had in session. A night
    with no line to hurt is a broken promise, never a silent pass."""
    record = life.live(on)
    listed = [b.order_id for b in halt.morning(life.desk, on)[halt.Blocker.UNREAD]]
    sessions = {x.symbol for x in life.market if venues.sessions(x.venue, on, on)}
    expected = sorted(x.symbol for x in named)
    named_once = sorted(s for s in listed if s in sessions) == expected
    life.promise(promise, bool(named) and record.stopped == 0 and named_once)


def one_line_prices(life: _Life, on: date) -> bool:
    """One night's fault in one line's prices, the nights taking turns by the date. False when a
    dollar line is held on a rateless night: the day's record cannot price the book (it stops
    the day, by rule), so that night is lived plain and the fault still owed."""
    if on.toordinal() % 2 == 0 or not _dollars_held(life):
        (_no_bar, _no_rate)[on.toordinal() % 2](life, on)
        return True
    life.live(on)
    return False


def _dollars_held(life: _Life) -> bool:
    """Whether the desk holds a dollar line, the day's record being unable to price it unrated."""
    held = book.positions(life.desk)
    return any(x.currency == "USD" and held.get(x.symbol) for x in life.market)


def _no_bar(life: _Life, on: date) -> None:
    """One line's bar before this round is missing: it is named, and the rest trade."""
    line = _line(life, on)
    if line is None:
        _lived(life, on, NO_BAR, set())
        return
    whole = life.market[line]
    at = upto(whole, on - timedelta(days=1)) - 1  #: the day's own bar is in the archive too
    life.market[line] = (*whole[:at], *whole[at + 1 :])
    try:
        _lived(life, on, NO_BAR, {line})
    finally:
        life.market[line] = whole


def _no_rate(life: _Life, on: date) -> None:
    """The dollar has no rate in pounds this round: each dollar line is named, sterling trades."""
    open_ = (x for x in life.begun(on) if venues.sessions(x.venue, on, on))
    dollars = {x for x in open_ if x.currency == "USD"}
    rates = life.rates
    life.rates = {c: r for c, r in rates.items() if c != "USD"}
    try:
        _lived(life, on, NO_RATE, dollars)
    finally:
        life.rates = rates
