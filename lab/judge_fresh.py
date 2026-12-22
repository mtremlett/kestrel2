"""judge_fresh - THE PAPER TICKET'S PRICES, `python -m lab.judge_fresh` (RB-389): the desk's own
store up to the last finished session, and whether they may be bought on, in plain words.

The board judges on prices to `ladder.END`, frozen on purpose: a later end is a new set of trials.
A ticket decides what to hold now, so it alone reads past that end, and nothing read here judges a
strategy. The lines, units and dividends are the board's: each fund's twin with its dividends in,
as the store holds it. The days since the frozen end are asked for a jump no market makes (a wrong
unit, a split, a bad join), for a session missing by the funds' own exchange's calendar (never
London's) and for a dividend kept in one series and not the other."""

from __future__ import annotations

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
from lab import history_bars, ladder
from lab.judge_board import funds

Door = Callable[[Line], Sequence[Bar]]
TWIN_SHORT = Decimal("0.005")  #: how far a fund's twin may move short of the fund itself
DIVIDEND = Decimal("0.10")  #: the most one session's dividend may add to it


def last_session(line: Line, now: datetime) -> date:
    """The last session of the line's own exchange that had ended by `now`: a half day at its early
    close, a holiday never."""
    days = venues.sessions(line.venue, now.date() - timedelta(10), now.date())
    return max(day for day in days if venues.hours(line.venue, day).auction <= now)


class Fresh:
    """Each line's daily bars from the desk's store, as the ladder's own door serves them, with
    dividends or as `traded`, but up to the last session finished by `now`, never one trading."""

    def __init__(self, path: Path, now: datetime) -> None:
        self.now = now
        self._read = cache(partial(self._held, partial(bars.total_return, path)))
        self._raw = cache(partial(self._held, partial(bars.daily, path)))

    def __call__(self, line: Line) -> Sequence[Bar]:
        return self._read(line)

    def traded(self, line: Line) -> Sequence[Bar]:
        """The line's bars as traded, dividends never added back."""
        return self._raw(line)

    def _held(self, served: Door, line: Line) -> Sequence[Bar]:
        until = last_session(line, self.now)
        return [bar for bar in history_bars._named(lambda: served(line)) if bar.day <= until]


def reader(home: Path, now: datetime) -> Fresh:
    """The ticket's door on the store in `home`."""
    return Fresh(history_bars.database(home), now)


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
    for line in (fund, replace(fund, symbol=fund.symbol + TAG)):
        held = door(line)
        if not held or held[-1].day != last:
            ends = f"end on {held[-1].day}, another day than" if held else "are none, not to"
            return f"{line.symbol}'s prices {ends} the last finished session, {last}"
        if gap := _gap(fund, held, last):
            return f"{line.symbol} has no price for {gap}, or one on a day {fund.venue} was shut"
        moves = _moves(held)
        for day, move in moves.items():
            if not 1 / JUMP < move < JUMP:
                return f"{line.symbol}'s price jumps {move:.4f} times on {day}: a unit or a split"
        moved.append(moves)
    traded, twin = moved
    for day, move in traded.items():
        if not -TWIN_SHORT <= twin[day] / move - 1 <= DIVIDEND:
            return f"{fund.symbol}'s dividends do not join on {day}: {twin[day] / move:.4f} times"
    return ""


def faults(door: Door, now: datetime, among: Sequence[Line] = ()) -> tuple[str, ...]:
    """Why no ticket may be made on these prices at `now`, a line a fund (the board's, or those
    `among`); none when one may. A store that cannot be read (locked, or not there) is the one
    answer: the rest never wait too."""
    found: list[str] = []
    for fund in among or funds():
        try:
            why = _fund(door, fund, now)
        except (LookupError, ValueError, OSError, sqlite3.Error) as lost:
            return (*found, f"{fund.symbol}'s prices cannot be read now: {lost}")
        found += [why] if why else []
    return tuple(found)


def main(home: Path, now: datetime) -> int:
    """Say whether the prices a paper ticket reads are fresh and whole; 1 when they are not."""
    last = last_session(funds()[0], now)
    found = faults(reader(home, now), now)
    good = f"FRESH: all {len(funds())} funds, dividends in, reach {last}, the last finished session"
    bad = f"NOT FRESH, no paper ticket can be made: {'; '.join(found)}"
    sys.stdout.write(f"paper ticket prices {bad if found else good}\n")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)))
