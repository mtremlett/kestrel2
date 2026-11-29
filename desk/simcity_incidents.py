"""simcity_incidents: SimCity's scenarios for the nights of 23 November, when desk-day died on
ValueError 'not the desk's records' (the live records.csv was written before the FX columns) and
keeper-live reported MISSED for a line the broker cannot define, beside a line with no bar; and
24 November, when it died on Disconnected (the gateway's 2110, as the day read the broker)."""

from __future__ import annotations

import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from desk import day_parts, keeper_live, live, venues
from desk.broker import Disconnected
from desk.lines import YARDSTICK, Line
from desk.spans import Timed

if TYPE_CHECKING:
    from desk.simcity import _Life

OLD = "records kept before currency and interest are read, never refused, and the day goes on"
UNDEFINED = "a line the broker cannot define is untradeable, never a miss, beside one with no bar"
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


def undefined_line(life: _Life, on: date) -> None:
    """Two hours into the session the broker has no definition for one line (IDTL) and no bar for
    another (2MU). The keeper's live run names only the second as missed, the first untradeable."""
    lines = sorted((x for x in life.market if x.venue == YARDSTICK.venue), key=lambda x: x.symbol)
    if venues.sessions(YARDSTICK.venue, on, on) != (on,) or len(lines) < 2:
        life.live(on)  #: no hours, or no pair of lines, to meet it in
        return
    now = venues.hours(YARDSTICK.venue, on).open + timedelta(hours=2)
    nothing, undefined = lines[0], lines[1]

    def ask(line: Line, _at: datetime) -> tuple[Timed, ...]:
        if line == undefined:
            raise live.Untradeable(
                f"no IBKR real-time data on paper for {line.symbol}: no definition"
            )
        return ()

    hot = life.desk / "undefined-bars.db"
    words, missed = keeper_live.minute_round(hot, lines[:2], now, ask)
    named = [x for x in missed if undefined.symbol in x]
    life.promise(
        UNDEFINED,
        len(missed) == 1
        and nothing.symbol in missed[0]
        and not named
        and f"untradeable: {undefined.symbol}" in words,
    )
    life.live(on)


LINK_LOST = "a link lost as the day reads the broker ends that day by name; nothing is sent"
_2110 = "the gateway says 2110: Connectivity between Trader Workstation and server is broken."


def link_lost(life: _Life, on: date) -> None:
    """The gateway's 2110 (24 November, desk-day, Disconnected) arrives as the day reads what the
    broker holds, before any order: the day must end naming it, nothing sent;
    the link restored, the same day then runs."""
    sent = len(life.pretend.submitted())

    def broken() -> object:
        raise Disconnected(_2110)

    life.pretend.holdings = broken  # type: ignore[method-assign,assignment]  # the read fails
    try:
        life.attempt(on)
    except Disconnected as lost:  #: the day's own word that it cannot know the broker's side
        named = "2110" in str(lost)
    else:
        named = False
    finally:
        del life.pretend.holdings  # the link is restored
    life.promise(LINK_LOST, named and len(life.pretend.submitted()) == sent)
    life.live(on)
