"""simcity_incidents: SimCity's scenarios for the nights of 23 November, when desk-day died on
ValueError 'not the desk's records' (the live records.csv was written before the FX columns), and
24 November, when it died on Disconnected (the gateway's 2110, as the day read the broker)."""

from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from desk import book, day_parts
from desk.broker import Disconnected

if TYPE_CHECKING:
    from desk.simcity import _Life

OLD = "records kept before currency and interest are read, never refused, and the day goes on"
_NAMES = "day,profit,commission,spread,slippage,currency,uk_taxes,market,worth,counted,heat"
_FIRST = "2026-11-16,-35.95,3.76,1.85,1.85,0.55,0.00,-36.26,3675.63,2,163.15,,0"


def old_records(life: _Life, on: date) -> None:
    """A records.csv in the header written before the FX columns: read as its one record, its
    currency charge in place."""
    try:
        rows = list(csv.reader([f"{_NAMES},halted,stopped,differ", _FIRST]))
        kept = day_parts._made(rows)  # noqa: SLF001  #: read by lines: the day's file counts are the real files'
        read = [(r.day, r.profit, r.costs.currency) for r in kept] == [
            (date(2026, 11, 16), Decimal("-35.95"), Decimal("0.55"))
        ]
    except ValueError:  #: the refusal of 23 November: the promise fails, the day goes on
        read = False
    life.promise(OLD, read)
    life.live(on)


LINK_LOST = "a link lost as the day reads the broker ends that day by name; nothing is sent"
_2110 = "the gateway says 2110: Connectivity between Trader Workstation and server is broken."


def link_lost(life: _Life, on: date) -> None:
    """The gateway's 2110 (24 November, desk-day, Disconnected) arrives as the day reads what the
    broker holds, before any order: the day must end naming it, nothing sent, the book as it was;
    the link restored, the same day then runs."""
    sent, before = len(life.pretend.submitted()), book.positions(life.desk)

    def broken() -> object:
        raise Disconnected(_2110)

    reads = ("holdings",)
    for read in reads:  # the read of what the broker holds fails: the link is down
        setattr(life.pretend, read, broken)
    try:
        life.attempt(on)
    except Disconnected as lost:  #: the day's own word that it cannot know the broker's side
        named = "2110" in str(lost)
    else:
        named = False
    finally:
        for read in reads:
            delattr(life.pretend, read)  # the link is restored
    still = len(life.pretend.submitted()) == sent and book.positions(life.desk) == before
    life.promise(LINK_LOST, named and still)
    life.live(on)
