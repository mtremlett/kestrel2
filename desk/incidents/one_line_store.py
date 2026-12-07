"""incident one_line_store: one held line's reference or history goes wrong on a night, and the
desk names that line once while every other line trades its round (his 4 Dec, O250 (A)): a split
overnight (today's price a tenth of the old) or its history read cut short (timed out, rows
locked). A third night, the line gone from LINES while held, stops the day in desk/restop.py
(`named[symbol]`) and waits for that fix. The night is drawn by the line hurt."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import TYPE_CHECKING, Literal
from zlib import crc32

from desk import book, halt, venues
from desk.store_parts import upto

if TYPE_CHECKING:
    from desk.simcity import _Life

STORE_FAULTED = "a held line whose reference or history faults is named once, the rest trade"
LOST = 5  #: the bars of a held line's history a timed-out read never brought


def night_of(symbol: str) -> int:
    """The line's fault: 0 a split overnight, 1 its history read cut short. The two take turns by
    the line, as one_line_orders' do: the rounds that send any order have little else in common."""
    return crc32(symbol.encode()) % 2


def _money(life: _Life, symbol: str) -> tuple[object, ...]:
    """What the broker holds of the line and the stops it rests for it, each side's."""
    broker = life.pretend
    stops = (broker.resting_stops(zoo).get(symbol) for zoo in (False, True))
    return dict(broker.holdings()).get(symbol), *stops


def one_line_store(life: _Life, on: date) -> str | Literal[False]:
    """One night's fault in one held line's reference (split) or history (cut). Returns the line
    hurt; False when no held line has the day's bar, or no other order was sent: the night stays
    owed, never judged empty. Promised: the day was not stopped, the line is named once on the
    morning's list, its shares and stops are as they were with no order sent for it, and every
    other order sent had its fill."""
    held = book.positions(life.desk)
    mine = [
        x
        for x in life.begun(on)
        if x.symbol in held
        and venues.sessions(x.venue, on, on)
        and (n := upto(life.market[x], on)) > LOST
        and life.market[x][n - 1].day == on
    ]
    if not mine:
        life.live(on)
        return False
    line = life.rng.choice(mine)
    whole, money, seen = life.market[line], _money(life, line.symbol), len(life.pretend.submitted())
    at = upto(whole, on) - 1  #: the day's own bar, whose open is the live price
    if night_of(line.symbol) == 0:  #: split ten for one overnight, the old prices not adjusted
        bar = whole[at]
        tenth = replace(
            bar, open=bar.open / 10, high=bar.high / 10, low=bar.low / 10, close=bar.close / 10
        )
        life.market[line] = (*whole[:at], tenth, *whole[at + 1 :])
    else:  #: the history read timed out before its last bars
        life.market[line] = (*whole[: at - LOST], *whole[at:])
    try:
        record = life.live(on)
    finally:
        life.market[line] = whole
    sent = {i: i.rsplit("-", 1)[-1] for i in life.pretend.submitted()[seen:]}
    others = [i for i, symbol in sent.items() if symbol != line.symbol]
    if not others:
        return False
    named = sum(
        b.order_id.rsplit("-", 1)[-1] == line.symbol
        for listed in halt.morning(life.desk, on).values()
        for b in listed
    )
    untouched = _money(life, line.symbol) == money and len(others) == len(sent)
    traded = all(r and r.fills for r in map(life.pretend.report, others))
    life.promise(STORE_FAULTED, record.stopped == 0 and named == 1 and untouched and traded)
    return line.symbol
