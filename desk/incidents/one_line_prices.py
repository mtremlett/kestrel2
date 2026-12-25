"""incident one_line_prices: one line's prices fail on a night (no bar, no rate), and the desk
names that line once on the morning's list while every other line trades its round (his 4 Dec,
O250 (A)): no bar this round, no rate for its currency, a price of 0, below 0 or tenfold."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from desk import book, halt, venues
from desk.incidents.one_line_stops import lived
from desk.lines import YARDSTICK, Line
from desk.store_parts import upto

if TYPE_CHECKING:
    from desk.simcity import _Life

ONE_LINE = "a line whose prices fail is named once and every other line trades its round"
NO_BAR = "a line with no bar this round is named once and every other line trades"
NO_RATE = "a line whose currency has no rate is named once and every other line trades"
NO_PRICE = "a line priced at 0, below 0 or tenfold is named once and every other line trades"


def _line(life: _Life, on: date) -> Line | None:
    """A sterling line to hurt: not the yardstick, its venue in session, a bar before the day and
    one dated the day itself (so the one removed or spoiled is the day's own, never another)."""
    return next(
        (
            x
            for x in life.begun(on)
            if x != YARDSTICK
            and x.currency == "GBP"
            and venues.sessions(x.venue, on, on)
            and 0 < upto(life.market[x], on - timedelta(days=1)) < upto(life.market[x], on)
        ),
        None,
    )


def _lived(life: _Life, on: date, promise: str, named: set[Line], currency: str) -> bool | None:
    """The day lived: promised that its round was sent with none refused, and the morning's list
    names each line of `named` once, and no other line that its venue had in session. A night
    drawn on a day no line of its currency trades (a London holiday the US keeps, 13 Apr 2020)
    is lived plainly and still owed (False); one with no line to hurt on a trading day is a
    broken promise, never a silent pass."""
    if not named and not any(
        x.currency == currency and venues.sessions(x.venue, on, on) for x in life.begun(on)
    ):
        life.live(on)
        return False
    record, gapped = lived(life, on)
    if gapped:  #: a rightful gap halt stopped the day: owed, as a stops night is (RB-764)
        return False
    listed = [b.order_id for b in halt.morning(life.desk, on)[halt.Blocker.UNREAD]]
    sessions = {x.symbol for x in life.market if venues.sessions(x.venue, on, on)}
    expected = sorted(x.symbol for x in named)
    named_once = sorted(s for s in listed if s in sessions) == expected
    life.promise(promise, bool(named) and record.stopped == 0 and named_once)
    return None


def one_line_prices(life: _Life, on: date) -> bool | None:
    """One night's fault in one line's prices, the nights taking turns by the date; False: still
    owed, its currency trading nowhere that day."""
    nights = (_no_bar, _no_rate, _bad_price)
    return nights[on.toordinal() % len(nights)](life, on)


def _no_bar(life: _Life, on: date) -> bool | None:
    """One line's bar before this round is missing: it is named, and the rest trade."""
    line = _line(life, on)
    if line is None:
        return _lived(life, on, NO_BAR, set(), "GBP")
    whole = life.market[line]
    at = upto(whole, on - timedelta(days=1)) - 1  #: the day's own bar is in the archive too
    life.market[line] = (*whole[:at], *whole[at + 1 :])
    try:
        return _lived(life, on, NO_BAR, {line}, "GBP")
    finally:
        life.market[line] = whole


def _no_rate(life: _Life, on: date) -> bool | None:
    """The dollar has no rate in pounds this round: each dollar line is named, sterling trades.
    After the day's record the store holds that day's rate, as it does by the next morning: a
    dollar share sold by its resting order that day is owed it, and the next record counts it."""
    open_ = (x for x in life.begun(on) if venues.sessions(x.venue, on, on))
    dollars = {x for x in open_ if x.currency == "USD"}
    rates = life.rates
    life.rates = {c: r for c, r in rates.items() if c != "USD"}
    try:
        return _lived(life, on, NO_RATE, dollars, "USD")
    finally:
        life.rates = rates
        book.record_rates(life.desk, on, rates)


def _bad_price(life: _Life, on: date) -> bool | None:
    """One line opens today at 0, below 0 or ten times its close, the three taking turns by the
    date: it is named, and the rest trade."""
    line = _line(life, on)
    if line is None:
        return _lived(life, on, NO_PRICE, set(), "GBP")
    whole = life.market[line]
    at = upto(whole, on) - 1  #: the day's own bar, whose open is the live price
    close = whole[at - 1].close
    bad = (Decimal(0), Decimal(-1), 10 * close)[(on.toordinal() // 3) % 3]
    life.market[line] = (*whole[:at], replace(whole[at], open=bad), *whole[at + 1 :])
    try:
        return _lived(life, on, NO_PRICE, {line}, "GBP")
    finally:
        life.market[line] = whole
