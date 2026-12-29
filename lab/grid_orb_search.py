"""His opening-range breakout searched on one line under his three stops, after costs (RB-881)."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk import bars as store
from desk import venues
from desk.spans import EPOCH, SPANS, Timed
from lab import cell, grid_orb, history_bars, universe
from lab.grid_search import LEG, trades_of
from lab.presets import STOP_BLOCKS

OPENINGS = (15, 30, 60)  #: the opening ranges tried, in minutes
QUARTER_MINUTES = SPANS["15m"].seconds // 60


class Row(NamedTuple):
    """One range under one stop: how many trades (an open one marked at the last close) and what a
    pound became less one. Where it could not be worked out, `refused` says why and both are
    None."""

    minutes: int
    stop: str
    trades: int | None
    gain: float | None
    refused: str = ""


def _held(venue: str, bars: Sequence[Timed]) -> tuple[list[Timed], NDArray[np.bool_]]:
    """The bars inside their day's session and, a column a range, in or out after each. The rule
    is out from the bar before the last, so the sale fills at the last bar's open, that day."""
    inside: list[Timed] = []
    day_of, minute, length = [], [], []
    for bar in bars:
        day = bar.start.date()
        if venues.sessions(venue, day, day) != (day,):
            continue
        hours = venues.hours(venue, day)
        if hours.open <= bar.start < hours.close:
            inside.append(bar)
            day_of.append(day.toordinal())
            minute.append((bar.start - hours.open) // timedelta(minutes=1))
            length.append((hours.close - hours.open) // timedelta(minutes=1))
    highs, lows, closes = (
        np.array([float(getattr(b, k)) for b in inside]) for k in ("high", "low", "close")
    )
    days, minutes, lengths = (np.array(x, dtype=np.int64) for x in (day_of, minute, length))
    ranges = np.array(OPENINGS, dtype=np.int64)
    held = np.zeros((len(inside), len(OPENINGS)), dtype=np.bool_)
    for session in set(length):  # a half-day ends sooner than a whole one
        on = lengths == session
        held[on] = grid_orb.opening_range_in(
            highs[on],
            lows[on],
            closes[on],
            days[on],
            minutes[on],
            QUARTER_MINUTES,
            session - QUARTER_MINUTES,
            ranges,
        )
    return inside, held


def search(venue: str, bars: Sequence[Timed]) -> list[Row]:
    """Each range's trades under each of his stops, at the open of the bar after the deciding
    one, both legs paying `LEG`."""
    if sealed := [bar.start.date() for bar in bars if bar.start.date() > history_bars.SEALED_TO]:
        raise ValueError(f"{sealed[0]}: sealed last year, after {history_bars.SEALED_TO}")
    inside, held = _held(venue, bars)
    if not inside:
        raise ValueError(f"none of {len(bars)} quarter hours is inside a {venue} session")
    rules = [(now & ~np.r_[False, now[:-1]], now) for now in held.T]  # buys, stays
    opens = [bar.open for bar in inside]
    rows = []
    for minutes, by_stop in zip(OPENINGS, cell.under_stops(inside, rules), strict=True):
        for stop, decided in by_stop.items():
            if isinstance(decided, str):
                rows.append(Row(minutes, stop.value, None, None, decided))
                continue
            trades = trades_of(decided, opens)
            pound = 1.0
            for _, _, paid, got in trades:
                pound *= (1 - LEG) ** 2 * float((inside[-1].close if got is None else got) / paid)
            rows.append(Row(minutes, stop.value, len(trades), pound - 1))
    return rows


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_orb_search VUSA`: the three ranges under his three stops over the
    line's quarter hours, none after `SEALED_TO`, every try in one file."""
    (symbol,) = argv
    named = [each for each in universe.UNIVERSE if each.symbol == symbol]
    if not named:
        raise ValueError(f"{symbol}: not on the research list")
    home, line = Path(env["KESTREL2_DATA"]), named[0]
    sealed = datetime.combine(history_bars.SEALED_TO + timedelta(1), time(), UTC)
    bars = store.timed(history_bars.database(home), line, "15m", EPOCH, sealed)
    if not bars:
        raise ValueError(f"{symbol}: no quarter-hour prices before the sealed year")
    rows = search(line.venue, bars)
    file = home / "grid_search" / f"opening-range-{line.venue}-{symbol}.jsonl"
    file.parent.mkdir(exist_ok=True)
    file.write_text("".join(json.dumps(row._asdict()) + "\n" for row in rows), encoding="utf-8")
    refused = [row.refused for row in rows if row.refused]
    unread = f"; {len(refused)} could not be called, the first: {refused[0]}" if refused else ""
    sys.stdout.write(
        f"{symbol}: {len(rows)} opening-range tries ({len(OPENINGS)} ranges under "
        f"{len(STOP_BLOCKS)} stops), kept in {file}{unread}\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
