"""universe_dollars - A TRADED LINE'S DOLLAR DAY NOBODY TRADED (RB-1108): each night the broker is
asked about it; its price takes the day, or the day is no longer read."""

from __future__ import annotations

import contextlib
import io
import sqlite3
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from pathlib import Path

from desk import audit, bars, history, store_parts, store_repair
from desk.bars import Source
from desk.lines import POLLED_LINES, POUND, Line, held
from desk.store import Bar, Refused
from lab.universe_broker import Broker, staged


def _in_dollars(path: Path, line: Line) -> list[date]:
    """A pound line's days nobody traded, not the broker's, whose close stands over the traded
    days either side by more than half the pound's rate (a ratio over its square root)."""
    try:
        held, source = bars.daily(path, line), bars.by_day(path, line)
        rates = {bar.day: bar.close for bar in bars.daily(path, POUND)}
    except (LookupError, FileNotFoundError):  # reason: no price or no rate held: none to judge
        return []
    recorded = {day for day, _ in line.real_moves} | line.requoted
    found = []
    for at, bar in enumerate(held):
        if bar.volume or source[bar.day] in audit.BROKERS or bar.day in recorded:
            continue
        rate = store_parts.pound_on(rates, bar.day)
        sides = (reversed(held[:at]), iter(held[at + 1 :]))
        near = [b for b in (next((x for x in side if x.volume), None) for side in sides) if b]
        if rate and near and all((bar.close / b.close) ** 2 > rate for b in near):
            found.append(bar.day)
    return found


def _stretch_days(path: Path, line: Line) -> list[date]:
    """A pound line's days inside the stretches the repair module's judge finds kept in dollars
    (store_repair.dollar_stretches), from its first day to the fall or rise back."""
    try:
        stretches = store_repair.dollar_stretches(path, line)
    except (LookupError, FileNotFoundError):  # reason: no price or no rate held: none to judge
        return []
    return [
        bar.day for bar in bars.daily(path, line) if any(a <= bar.day <= b for a, b in stretches)
    ]


def _mend_line(
    path: Path,
    line: Line,
    judge: Callable[[Path, Line], list[date]],
    broker: Broker,
    gone: str,
    unpriced_withdrawn: bool,
) -> tuple[str, list[str]]:
    """Ask the broker about one line's days the judge reads in dollars, batch by batch from the
    latest. Its price takes the day; a day it answers from before, and has none for, is withdrawn.
    With `unpriced_withdrawn`, any day answered without a price (an empty answer, or a refusal that
    is not a failure to reach it) is withdrawn too. Returns the refusal still standing and the days
    left in dollars, named."""
    stayed: list[str] = []
    left = judge(path, line)
    while left:
        upto = max(left)
        asked_for = [day for day in left if day > upto - history.RECENT]
        left = [day for day in left if day not in asked_for]
        answer = Refused(gone) if gone else broker([line], upto + timedelta(1))[line]
        reached = not (isinstance(answer, Refused) and history.unreached(answer))
        if isinstance(answer, Refused) and history.unreached(answer):
            gone = answer.reason
        heard = () if isinstance(answer, Refused) else answer
        given = [bar for bar in heard if bar.day in asked_for]
        theirs = {bar.day for bar in given}
        if unpriced_withdrawn:
            none = [d for d in asked_for if d not in theirs and reached]
        else:
            none = [d for d in asked_for if d not in theirs and any(b.day < d for b in heard)]
        if given:
            with bars.writing(path, Source.IBKR) as opened:
                opened.daily(line, given)
        if none:
            with bars.writing(path, Source.ARCHIVE) as opened:
                opened.daily(line, [], withdrawn=none)
        why = answer.reason if isinstance(answer, Refused) else "it gave too little"
        still = set(judge(path, line))  # a bar the store turned away stands yet
        stayed += [f"{line.symbol} {day} ({why})" for day in asked_for if day in still]
    return gone, stayed


def _never_asked(*_: object) -> Sequence[Bar]:
    """The hundredfold step takes no price from any source: asking one is a fault, said loudly."""
    raise AssertionError("the hundredfold step asks no price source")


def _hundredfold(path: Path) -> str:
    """The repair command's own HUNDREDFOLD WRITE step over every line the store holds, its
    printed lines kept out of the night's output: how many days it withdrew, its closing count of
    the moves over three times still read, or its refusal with the reason."""
    said, failed = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(failed):
            refused = store_repair.main(path, ["HUNDREDFOLD", "WRITE"], _never_asked)
    except (OSError, ValueError, LookupError, sqlite3.Error) as why:
        return f"; days a hundredfold not withdrawn: {why}"  # the night goes on, said here
    if refused:
        reason = failed.getvalue().strip() or "no reason said"
        return f"; days a hundredfold not withdrawn: {reason}"
    lines = said.getvalue().splitlines()
    withdrawn = sum(1 for line in lines if line.startswith("WITHDRAWN "))
    closing = [line for line in lines if line.startswith("LEFT FOR A PERSON:")]
    count = closing[-1] if closing else "could not tell how many moves are left"
    return f"; {withdrawn} days a hundredfold; {count}"


def mend(path: Path, broker: Broker) -> str:
    """Ask the broker about each day of the desk's pound lines that nobody traded and stands in
    dollars. Its price takes the day; where it answers from before the day and has none for it,
    the day is marked unread (the row kept); refused or not heard, it stays and is named.
    Then every plain pound line the store holds that the repair module's judge finds kept in
    dollars (a fund the desk does not trade too), in the same way, with an unpriced day withdrawn
    (the row kept, no longer read). First the repair command's hundredfold step, asking no source,
    takes out each day held a hundredfold out of its unit (the row kept, no longer read)."""
    withdrawn = _hundredfold(path)
    traded = [x for x in POLLED_LINES if x.currency == "GBP"]
    further = [held(*name) for name in store_repair.dollar_lines(path)]
    lines = [(x, _in_dollars, False) for x in traded] + [(x, _stretch_days, True) for x in further]
    stayed, gone = list[str](), ""
    with staged("dollar days", len(lines)) as done:
        for line, judge, unpriced in lines:
            gone, named = _mend_line(path, line, judge, broker, gone, unpriced)
            stayed += named
            done()
    unsettled = ""
    if stayed:
        unsettled = f"; days in dollars the broker did not settle: {', '.join(stayed)}"
    return withdrawn + unsettled
