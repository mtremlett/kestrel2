"""hundred - A HUNDRED NAMES TO TEST WITH (the operator's order of 27 December 2026): vetted
daily histories of the old Stooq store (hundred.toml, each with why it passed), given out in turn
by a written seed, so a failed run can be repeated and no lucky draw flatters a strategy. No
name is picked by how a strategy did on it. A company that died or was delisted is not in the
store, so none is on the list: a result on these names leans to the survivors.

`python -m lab.hundred <stooq_store>` checks every listed name again, read only."""

from __future__ import annotations

import ctypes
import hashlib
import os
import statistics
import sys
import tomllib
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path
from typing import NamedTuple

from desk import store, venues
from desk.lines import LINES, Line
from desk.store import Bar
from lab import headstart_days, universe

LIST = Path(__file__).with_name("hundred.toml")
HUNDRED = 100
SINCE = date(2007, 1, 1)  #: judged from here: two great falls inside
DAY = date(2026, 10, 24)  #: the day the store's Stooq rows were taken: only bars before it count
LEAST = 2500  #: clean sessions, about ten years
STALE = timedelta(days=7)  #: the last bar is this near the day judged
RUN, MISSING = 5, 0.01  #: the longest missing stretch, and the share of sessions missing
REPAIRED, IDLE = 0.005, 0.01  #: shares of bars with a repaired high or low, and with no volume
THIN = 10_000  #: the least median shares traded in a day
BELOW_NORMAL = 0x4000  #: the Windows process priority


def check(
    line: Line, bars: Sequence[Bar], day: date = DAY, since: date = SINCE, least: int = LEAST
) -> list[str]:
    """Why a line's daily bars are not fit to test with; none when they are. The judge of
    faults is the store's one (`store.judge`): jumps, units, frozen feeds, impossible bars."""
    mine = [b for b in bars if since <= b.day < day]
    if not mine:
        return ["history: no bar in the years judged"]
    kept, faults, _ = store.judge(line, mine, day)
    if not kept:
        return ["history: no clean bar"]
    why = []
    if len(kept) < least:
        why.append(f"history: {len(kept)} clean sessions, {least} needed")
    if day - kept[-1].day > STALE:
        why.append(f"ends: the last clean bar is {kept[-1].day}")
    held = {b.day for b in kept}
    every = venues.sessions(line.venue, kept[0].day, kept[-1].day)
    runs = [sum(1 for _ in g) for gone, g in groupby(every, lambda d: d not in held) if gone]
    if max(runs, default=0) > RUN or sum(runs) > MISSING * len(every):
        why.append(f"missing: {sum(runs)} sessions, the longest run {max(runs)}")
    hard = [f.what for f in faults if not f.noted and "sessions missing" not in f.what]
    repaired = [what for what in hard if " repaired: was " in what]
    wrong = [what for what in hard if what not in repaired]
    if wrong or len(repaired) > REPAIRED * len(kept):
        why.append(f"faults: {len(wrong) + len(repaired)}, the first: {(wrong or repaired)[0]}")
    idle = sum(b.volume == 0 for b in kept)
    if idle > IDLE * len(kept) or statistics.median(b.volume for b in kept) < THIN:
        why.append(f"traded: {idle} days of no volume, or a thin line")
    return why


class Draw(NamedTuple):
    """The names one run was given; its text is the record that repeats it."""

    seed: int
    run: int
    listed: str  #: a mark of the list drawn from: a changed list gives other names
    names: tuple[str, ...]

    def __str__(self) -> str:
        names = " ".join(self.names)
        return f"hundred seed={self.seed} run={self.run} list={self.listed}: {names}"


def listed(path: Path = LIST) -> dict[str, dict[str, str]]:
    """The committed names, each with its venue, kind and why it passed."""
    held: dict[str, dict[str, str]] = tomllib.loads(path.read_text(encoding="utf-8"))
    if len(held) != HUNDRED:
        raise ValueError(f"{path.name} holds {len(held)} names, not {HUNDRED}")
    return held


def draw(
    seed: int,
    run: int,
    count: int,
    names: Sequence[str] | None = None,
    say: Callable[[str], object] = print,
) -> Draw:
    """The count names of run number `run` (from 0) under the written seed: the seed fixes one
    order of the list, the runs walk it in turn and round again, so every name is given once
    before any is given twice."""
    held = tuple(names if names is not None else listed())
    if not 0 < count <= len(held) or run < 0:
        raise ValueError(f"run {run} of {count} names cannot be drawn from {len(held)}")
    order = sorted(held, key=lambda n: hashlib.sha256(f"{seed}:{n}".encode()).hexdigest())
    mark = hashlib.sha256(" ".join(sorted(held)).encode()).hexdigest()[:8]
    given = tuple(order[(run * count + i) % len(order)] for i in range(count))
    out = Draw(seed, run, mark, given)
    say(str(out))
    return out


def line_of(symbol: str, venue: str) -> Line:
    """The line as the desk records it (its splits and confirmed moves), else a plain one."""
    known = {(x.symbol, x.venue): x for x in (*universe.UNIVERSE, *universe.BROADS, *LINES)}
    money = "GBP" if venue == "LSE" else "USD"
    return known.get((symbol, venue)) or Line(symbol, venue, money, 1)


def main(argv: Sequence[str]) -> int:
    """Check every listed name in the store at argv[0], one at a time, below normal priority."""
    if os.name == "nt":
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        kernel.SetPriorityClass(kernel.GetCurrentProcess(), BELOW_NORMAL)
    bad = 0
    for symbol, row in listed().items():
        line = line_of(symbol, row["venue"])
        try:
            why = check(line, headstart_days.stooq_rows(line, Path(argv[0])))
        except (OSError, ValueError) as error:
            why = [str(error)]
        bad += bool(why)
        sys.stdout.write(f"{symbol} {'; '.join(why) or 'passes'}\n")
        sys.stdout.flush()
    sys.stdout.write(f"{HUNDRED - bad} of {HUNDRED} pass\n")
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
