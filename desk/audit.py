"""audit - THE STORE'S READ-ONLY AUDIT: every line and ticker the two databases hold,
re-checked through the checks that let its bars in, in one line of counts and faults by kind;
and, for the pre-flight before the open, each price database whole by SQLite's own check."""

from __future__ import annotations

import os
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import venues
from desk.bars import EPOCH, FIVE, HISTORY, LIVE, WAIT, checked, daily, files, five
from desk.collector import PRICE
from desk.lines import LINES, TRADED, Line
from desk.snapshot import DATABASES
from desk.store import AGREE
from desk.store import _clean as cleaned


def _audited(path: Path, venue: str, symbol: str, span: str) -> tuple[int, list[str]]:
    """One held line and span through the checks that let its bars in: how many bars, and
    every fault. A research ticker is no frozen line, so it is checked as a plain one."""
    if venue not in venues.RULES:
        return 0, [f"no calendar for venue {venue}"]
    plain = Line(symbol, venue, "GBP" if venue == "LSE" else "USD", 1)
    line = next((x for x in TRADED if (x.venue, x.symbol) == (venue, symbol)), plain)
    if span == FIVE:
        every = five(path, line, EPOCH, datetime(9999, 12, 31, tzinfo=UTC))
        return len(every), checked(line, every)[1]
    every_day = daily(path, line)
    end = max((b.day for b in every_day), default=date.today()) + timedelta(1)
    return len(every_day), [f.what for f in cleaned(line, every_day, end, end)[1]]


def audit(path: Path) -> str:
    """Every line and ticker the store (its short database at path) holds, re-checked
    read-only: one line of counts and faults by kind, the worst three lines named."""
    keys: list[tuple[str, str, str]] = []
    for file in files(path).values():
        with closing(sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True, timeout=WAIT)) as held:
            keys += held.execute("SELECT venue, symbol, span FROM held ORDER BY 1, 2, 3")
    total, kinds, worst = 0, Counter[str](), Counter[str]()
    for venue, symbol, span in keys:
        count, found = _audited(path, venue, symbol, span)
        total += count
        kinds.update(re.sub(r"\s+", " ", re.sub(r"[\d.:-]+", "", what)).strip() for what in found)
        worst[f"{symbol} on {venue} ({span})"] = len(found)
    named = ", ".join(f"{k} {n}" for k, n in worst.most_common(3) if n) or "none"
    by_kind = "; ".join(f"{n} {k}" for k, n in kinds.most_common()) or "none"
    return (
        f"bars audit: {len(keys)} lines, {total} bars, {sum(kinds.values())} faults"
        f" ({by_kind}); worst: {named}"
    )


class Broken(ValueError):
    """A price database missing, or failing SQLite's integrity check, named in SQLite's words."""


def _verdict(path: Path) -> str:
    """SQLite's quick integrity check of one database, read only: 'ok', or what is wrong. The
    full check did not finish in 15 minutes on the real stores (8 Dec); the quick one took 13
    minutes, beside the keepers' writes (the stores are in WAL mode). A database busy, locked
    or unopenable past WAIT is not checked: an OSError naming it, never a RED verdict."""
    try:
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=WAIT)) as held:
            rows = held.execute("PRAGMA quick_check(3)")  # its first three faults
            return "; ".join(row[0] for row in rows).replace("\n", "; ")
    except sqlite3.OperationalError as why:
        raise OSError(f"{path.name} not checked whole: {why}") from why
    except sqlite3.DatabaseError as why:  # malformed or no database at all: itself the verdict
        return str(why)


def whole(data: Path) -> str:
    """Each price database of `snapshot.DATABASES` under `data` through SQLite's integrity
    check, read only, for the pre-flight before the open: one line naming them whole, or
    `Broken` naming each that is RED, a missing one among them. A missing folder raises."""
    if not data.is_dir():
        raise FileNotFoundError(f"no data folder {data}: no price database checked whole")
    verdicts = {
        name: _verdict(path) if (path := data.resolve() / name).is_file() else "missing"
        for name in DATABASES
    }
    if red := [f"{name} RED: {said}" for name, said in verdicts.items() if said != "ok"]:
        raise Broken(f"price databases not whole: {'; '.join(red)}")
    return f"{len(verdicts)} price databases whole: {', '.join(verdicts)}"


class Unknown(LookupError):
    """No second opinion to set a store close beside: never green (pattern 10)."""


def _close_of(data: Path, symbol: str, day: date) -> Decimal | None:
    """The store's daily close of a line the desk trades on a day, None if it holds none."""
    line = next((x for x in LINES if x.symbol == symbol), None)
    try:
        held = daily(data / LIVE, line, since=day) if line else ()
    except LookupError:  # the store never held this line: no close to set beside
        return None
    return next((b.close for b in held if b.day == day), None)


def canary(data: Path, day: date) -> str:
    """Each line the collector priced for `day` (its `fact` rows of kind price) set beside the
    store's daily close: all within `store.AGREE` is one green line with the count; one apart
    raises `Broken` naming the line and both prices; no second opinion, or a line with no store
    close, raises `Unknown`, never green."""
    with closing(
        sqlite3.connect(f"{(data / HISTORY).as_uri()}?mode=ro", uri=True, timeout=WAIT)
    ) as db:
        told = db.execute(
            "SELECT subject, source, value FROM fact WHERE kind = ? AND at = ? ORDER BY 1, 2",
            (PRICE, str(day)),
        ).fetchall()
    if not told:
        raise Unknown(f"no second opinion for {day}: the collector priced no line")
    red, blind = [], []
    for symbol, source, value in told:
        held = _close_of(data, symbol, day)
        if held is None:
            blind.append(symbol)
        elif abs(Decimal(value) / held - 1) > AGREE:
            red.append(f"{symbol} {day} store {held} against {source} {value}")
    if red:
        raise Broken(f"canary RED: {'; '.join(red)}")
    if blind:
        raise Unknown(
            f"no second opinion for {day}: no store close of {', '.join(sorted(set(blind)))}"
        )
    return f"canary green: {len({symbol for symbol, _, _ in told})} lines agree on {day}"


if __name__ == "__main__":
    store = (
        Path(os.environ.get("KESTREL2_DATA") or sys.exit("audit: KESTREL2_DATA is unset")) / LIVE
    )
    if sys.argv[1:] != ["--audit"]:
        sys.exit("usage: KESTREL2_DATA=<data folder> python -m desk.audit --audit")
    if not all(file.is_file() for file in files(store).values()):
        sys.exit(f"bars --audit: no store at {store}")
    sys.stdout.write(f"{audit(store)}\n")
