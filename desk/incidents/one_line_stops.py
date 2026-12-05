"""incident one_line_stops: one line's fill is wrong at the broker on a night (a fill for a line
the book does not know), and the desk names that line once on the morning's list while every other
line trades its round (his 4 Dec, O250 (A)). Owed: the nights of a stop resting only on the other
side (IDTL, 4 Dec) and of two stops resting for one line, which the book's reckoning cannot name
until each side's stops are counted apart (zoo-own-side)."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from desk import halt

if TYPE_CHECKING:
    from desk.simcity import _Life

NOT_KNOWN = "a fill for a line the book does not know is named once and every other line trades"
STRANGER = "ZZSTOP"  #: a ticker in no line of the desk's: its shares are no stop's, no book's
SHARES = 5


def one_line_stops(life: _Life, on: date) -> list[str]:
    """One night's fault in one line's fills: shares of a line no line of the desk's is appear at
    the broker. The promise is kept when that line is named once, no other line is on the book's
    list, every order sent trades and the day was not stopped. Returns the line hurt."""
    broker = life.pretend
    broker.inject(STRANGER, SHARES)
    seen = len(broker.submitted())
    try:
        record = life.live(on)
    finally:
        broker.inject(STRANGER, -SHARES)  #: what the night planted is taken away
    told = [b.reason.partition(":")[0] for b in halt.morning(life.desk, on)[halt.Blocker.BOOK]]
    sent = {i.removesuffix("-r1") for i in broker.submitted()[seen:]}
    traded = all(r and r.fills for r in (broker.report(i) for i in sent))
    life.promise(NOT_KNOWN, record.stopped == 0 and told == [STRANGER] and traded)
    return [STRANGER]
