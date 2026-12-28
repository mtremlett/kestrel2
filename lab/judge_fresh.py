"""judge_fresh - THE PAPER TICKET'S PRICES, `python -m lab.judge_fresh` (RB-389): the desk's own
store up to the last finished session, and whether they may be bought on, in plain words.

The board judges on prices to `ladder.END`, frozen on purpose: a later end is a new set of trials.
A ticket decides what to hold now, so it alone reads past that end, and nothing read here judges a
strategy. The lines, units and dividends are the board's: each fund's twin with its dividends in,
as the store holds it. The days since the frozen end are asked for a jump no market makes (a wrong
unit, a split, a bad join), for a session missing by the funds' own exchange's calendar (never
London's) and for a dividend kept in one series and not the other."""

from __future__ import annotations

import math
import os
import sqlite3
import sys
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import cache, partial
from pathlib import Path

from desk import bars, venues
from desk.lines import TAG, Line
from desk.store import JUMP, Bar
from lab import history_bars, judge_inputs, judge_rung_command, ladder
from lab.judge_board import funds

Door = Callable[[Line], Sequence[Bar]]
TWIN_SHORT = Decimal("0.005")  #: how far a fund's twin may move short of the fund itself
DIVIDEND = Decimal("0.10")  #: the most one session's dividend may add to it


def last_session(line: Line, now: datetime) -> date:
    """The last session of the line's own exchange that had ended by `now`: a half day at its early
    close, a holiday never."""
    days = venues.sessions(line.venue, now.date() - timedelta(10), now.date())
    return max(day for day in days if venues.hours(line.venue, day).auction <= now)


class Until:
    """A door's daily bars up to one day a line, each read once: `whole`, with dividends as the
    ladder's own door serves them, and `traded`, as a card's row may ask them."""

    def __init__(self, whole: Door, traded: Door, until: Callable[[Line], date]) -> None:
        self._until = until
        self._whole = cache(partial(self._cut, whole))
        self.traded: Door = cache(partial(self._cut, traded))

    def __call__(self, line: Line) -> Sequence[Bar]:
        return self._whole(line)

    def _cut(self, door: Door, line: Line) -> Sequence[Bar]:
        last = self._until(line)
        return [bar for bar in door(line) if bar.day <= last]


def reader(home: Path, now: datetime) -> Until:
    """Each line's daily bars from the desk's store, as the ladder's own door serves them but up to
    the last session finished by `now`, never one still trading."""
    path = history_bars.database(home)
    return Until(
        lambda line: history_bars._named(lambda: bars.total_return(path, line)),
        lambda line: history_bars._named(lambda: bars.daily(path, line)),
        partial(last_session, now=now),
    )


def _moves(series: Sequence[Bar]) -> dict[date, Decimal]:
    """Each session's close over the one before it, from the board's last judged day on."""
    pairs = zip(series, series[1:], strict=False)
    return {new.day: new.close / old.close for old, new in pairs if new.day >= ladder.END}


def _gap(fund: Line, series: Sequence[Bar], last: date) -> date | None:
    """The first day from the board's last judged one to `last` on which the series and the fund's
    own exchange disagree that there was a session; None when there is none."""
    due = set(venues.sessions(fund.venue, ladder.END, last))
    return min(due ^ {bar.day for bar in series if bar.day >= ladder.END}, default=None)


def _fund(door: Door, fund: Line, now: datetime) -> str:
    """Why one fund's prices may not be bought on; "" when they may."""
    last, moved = last_session(fund, now), []
    for line in (fund, replace(fund, symbol=fund.symbol + TAG, adjusted=True)):
        held = door(line)
        if not held or held[-1].day != last:
            ends = f"end on {held[-1].day}, another day than" if held else "are none, not to"
            return f"{line.symbol}'s prices {ends} the last finished session, {last}"
        if gap := _gap(fund, held, last):
            return f"{line.symbol} has no price for {gap}, or one on a day {fund.venue} was shut"
        moves = _moves(held)
        for day, move in moves.items():
            if not 1 / judge_inputs.UNIT_JUMP < move < judge_inputs.UNIT_JUMP:
                return f"{line.symbol}'s price jumps {move:.4f} times on {day}: two units"
        moved.append(moves)
    traded, twin = moved
    for day, move in traded.items():
        jumped = not all(1 / JUMP < m < JUMP for m in (move, twin[day]))  #: `jump`'s to name
        if not jumped and not -TWIN_SHORT <= twin[day] / move - 1 <= DIVIDEND:
            return f"{fund.symbol}'s dividends do not join on {day}: {twin[day] / move:.4f} times"
    return ""


def jumps(door: Door, fund: Line) -> list[tuple[str, date, Decimal]]:
    """Each day since the frozen end on which a fund, or its twin, moved further than the store
    believes and no record of the fund's own explains: the series, the day and the move."""
    judge_rung_command.check(door, [fund])
    true = judge_rung_command.TRUE[fund.symbol]
    return [
        (line.symbol, day, move)
        for line in (fund, replace(fund, symbol=fund.symbol + TAG, adjusted=True))
        for day, move in _moves(door(line)).items()
        if not 1 / JUMP < move < JUMP
        and not abs(float(move) / true.get(str(day), math.inf) - 1) <= judge_inputs.WITHIN
    ]


def jump(door: Door, fund: Line) -> str:
    """The first of them in words, or "": the strategies it moves wait (`judge_ticket.doubt`)."""
    for symbol, day, move in jumps(door, fund):
        return f"{symbol}'s price jumps {move:.4f} times on {day}: a unit or a split"
    return ""


def _late(door: Door, lines: Sequence[Line]) -> list[str]:
    """Each fund whose first price comes over two years after the latest first of all the others."""
    firsts = {line.symbol: held[0].day for line in lines if (held := door(line))}
    found = []
    for name, first in firsts.items():
        rest = [day for other, day in firsts.items() if other != name]
        if rest and first - max(rest) > timedelta(days=730):
            found.append(
                f"{name}'s prices start {first}, years after the other funds' ({max(rest)})"
            )
    return found


def faults(door: Door, now: datetime, among: Sequence[Line] = ()) -> tuple[str, ...]:
    """Why no ticket may be made on these prices at `now`, a line a fund (the board's, unless
    `among` names them, and then their jumps too: the board's stop only the strategies on that fund,
    `judge_ticket.doubt`); none when one may. A store that cannot be read (locked, or not there) is
    the one answer: the rest never wait too."""
    found: list[str] = []
    lines = among or funds()
    try:
        found += _late(door, lines)
    except (LookupError, ValueError, OSError, sqlite3.Error) as lost:
        return (f"{lines[0].symbol}'s prices cannot be read now: {lost}",)
    for fund in lines:
        try:
            why = _fund(door, fund, now) or (jump(door, fund) if among else "")
        except (LookupError, ValueError, OSError, sqlite3.Error) as lost:
            return (*found, f"{fund.symbol}'s prices cannot be read now: {lost}")
        found += [why] if why else []
    return tuple(found)


def main(home: Path, now: datetime) -> int:
    """Say whether the prices a paper ticket reads are fresh and whole; 1 when they are not."""
    last = last_session(funds()[0], now)
    found = faults(reader(home, now), now, funds())
    good = f"FRESH: all {len(funds())} funds, dividends in, reach {last}, the last finished session"
    bad = f"NOT FRESH, no paper ticket can be made: {'; '.join(found)}"
    sys.stdout.write(f"paper ticket prices {bad if found else good}\n")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)))
