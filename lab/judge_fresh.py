"""judge_fresh - THE PAPER TICKET'S PRICES, `python -m lab.judge_fresh` (RB-389): the desk's own
store up to the last finished session, and whether they may be bought on, in plain words.

The board judges on prices to `ladder.END`, frozen on purpose: a later end is a new set of trials.
A ticket decides what to hold now, so it alone reads past that end, and nothing read here judges a
strategy. The lines, units and dividends are the board's: each fund's twin with its dividends in,
as the store holds it. The days since the frozen end are asked for a jump no market makes (a wrong
unit, a split, a bad join) and for a dividend kept in one series and not the other."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import cache
from pathlib import Path

from desk import bars
from desk.lines import TAG, Line
from desk.quality import _last_session as last_session
from desk.store import JUMP, Bar
from lab import history_bars, ladder
from lab.judge_board import funds

Door = Callable[[Line], Sequence[Bar]]
ROUNDING = Decimal("0.005")  #: how far a fund's twin may move short of the fund itself
DIVIDEND = Decimal("0.10")  #: the most one session's dividend may add to it


def reader(home: Path, now: datetime) -> Door:
    """Each line's daily bars from the desk's store, as the ladder's own door serves them but up to
    the last session finished by `now`, never one still trading."""
    path = history_bars.database(home)

    @cache
    def read(line: Line) -> Sequence[Bar]:
        until = last_session(line, now)
        held = history_bars._named(lambda: bars.total_return(path, line))
        return [bar for bar in held if bar.day <= until]

    return read


def _moves(series: Sequence[Bar]) -> dict[date, Decimal]:
    """Each session's close over the one before it, from the board's last judged day on."""
    pairs = zip(series, series[1:], strict=False)
    return {new.day: new.close / old.close for old, new in pairs if new.day >= ladder.END}


def _fund(door: Door, fund: Line, now: datetime) -> str:
    """Why one fund's prices may not be bought on; "" when they may."""
    last, moved = last_session(fund, now), []
    for line in (fund, replace(fund, symbol=fund.symbol + TAG)):
        held = door(line)
        if not held or held[-1].day != last:
            ends = f"end on {held[-1].day}, another day than" if held else "are none, not to"
            return f"{line.symbol}'s prices {ends} the last finished session, {last}"
        moves = _moves(held)
        for day, move in moves.items():
            if not 1 / JUMP < move < JUMP:
                return f"{line.symbol}'s price jumps {move:.4f} times on {day}: a unit or a split"
        moved.append(moves)
    traded, twin = moved
    if traded.keys() != twin.keys():
        return f"{fund.symbol} and its twin with dividends lack each other's sessions"
    for day, move in traded.items():
        if not -ROUNDING <= twin[day] / move - 1 <= DIVIDEND:
            return f"{fund.symbol}'s dividends do not join on {day}: {twin[day] / move:.4f} times"
    return ""


def faults(door: Door, now: datetime) -> tuple[str, ...]:
    """Why no ticket may be made on these prices at `now`, a line a fund; none when one may."""
    return tuple(why for fund in funds() if (why := _fund(door, fund, now)))


def main(home: Path, now: datetime) -> int:
    """Say whether the prices a paper ticket reads are fresh and whole; 1 when they are not."""
    last = last_session(funds()[0], now)
    try:
        found = faults(reader(home, now), now)
    except (ValueError, FileNotFoundError) as why:  # reason: a store without a fund is the answer
        found = (str(why),)
    good = f"FRESH: all {len(funds())} funds, dividends in, reach {last}, the last finished session"
    bad = f"NOT FRESH, no paper ticket can be made: {'; '.join(found)}"
    sys.stdout.write(f"paper ticket prices {bad if found else good}\n")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)))
