"""incident one_line_store: one held line's reference or history goes wrong on a night, and the
desk names that line once while every other line trades its round (his 4 Dec, O250 (A)): a split
overnight (today's price a tenth of the old) or its history read cut short (timed out, rows
locked). A third night, the line gone from LINES while held, stops the day in desk/restop.py
(`named[symbol]`) and waits for that fix. The night is drawn by the world's seed and the date."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import TYPE_CHECKING

from desk import book, halt, venues
from desk.store_parts import upto

if TYPE_CHECKING:
    from desk.simcity import _Life

STORE_FAULTED = "a held line whose reference or history faults is named once, the rest trade"
LOST = 5  #: the bars of a held line's history a timed-out read never brought


def one_line_store(life: _Life, on: date) -> str | bool:
    """One night's fault in one held line's reference (split) or history (cut). Returns the line
    hurt; False when no held line trades today: the night stays owed, never judged empty.
    Promised: the day was not stopped, the line is named once on the morning's list and every
    other order sent had its fill."""
    held = book.positions(life.desk)
    mine = [
        x
        for x in life.begun(on)
        if x.symbol in held and venues.sessions(x.venue, on, on) and upto(life.market[x], on) > LOST
    ]
    if not mine:
        life.live(on)
        return False
    line, night = life.rng.choice(mine), (life.seed + on.toordinal()) % 2
    whole = life.market[line]
    at = upto(whole, on) - 1  #: the day's own bar, whose open is the live price
    if night == 0:  #: split ten for one overnight, the archive's old prices not adjusted
        bar = whole[at]
        tenth = replace(
            bar, open=bar.open / 10, high=bar.high / 10, low=bar.low / 10, close=bar.close / 10
        )
        life.market[line] = (*whole[:at], tenth, *whole[at + 1 :])
    else:  #: the history read timed out before its last bars
        life.market[line] = (*whole[: at - LOST], *whole[at:])
    seen = len(life.pretend.submitted())
    try:
        record = life.live(on)
    finally:
        life.market[line] = whole
    sent = life.pretend.submitted()[seen:]
    others = {i for i in sent if i.rsplit("-", 1)[1] != line.symbol}
    traded = all(r and r.fills for r in map(life.pretend.report, others))
    named = sum(
        line.symbol in f"{b.order_id} {b.reason}"
        for listed in halt.morning(life.desk, on).values()
        for b in listed
    )
    life.promise(STORE_FAULTED, record.stopped == 0 and named == 1 and traded)
    return line.symbol
