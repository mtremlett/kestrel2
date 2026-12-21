"""audit - THE STORE'S READ-ONLY AUDIT: every line and ticker the two databases hold,
re-checked through the checks that let its bars in, in one line of counts and faults by kind;
and, for the pre-flight before the open, each price database whole by SQLite's own check."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import lines, listing, store, store_parts, store_scope, venues
from desk.bars import DAILY, EPOCH, FIVE, HISTORY, LIVE, WAIT, checked, daily, files, five
from desk.collector import PRICE
from desk.lines import LINES, Line
from desk.snapshot import DATABASES
from desk.store import AGREE
from desk.store import _clean as cleaned


def line_of(venue: str, symbol: str) -> Line:
    """The line a held ticker is: the polled one with its facts, else a plain one."""
    return lines.held(venue, symbol)


def _audited(path: Path, venue: str, symbol: str, span: str) -> tuple[int, list[str]]:
    """One held line and span through the checks that let its bars in: how many bars, and
    every fault. A polled line (held, watched or studied) is judged on its own facts; only a ticker
    the master does not hold is checked as a plain one."""
    if venue not in venues.RULES:
        return 0, [f"no calendar for venue {venue}"]
    line = line_of(venue, symbol)
    if span == FIVE:
        every = five(path, line, EPOCH, datetime(9999, 12, 31, tzinfo=UTC))
        return len(every), checked(line, every)[1]
    every_day = daily(path, line)
    end = max((b.day for b in every_day), default=date.today()) + timedelta(1)
    return len(every_day), [f.what for f in cleaned(line, every_day, end, end)[1]]


#: what a line's held rows come to, in one SQL pass that builds no bar: a changed, added or
#: restated row moves one of these sums
_PRINT = (
    "SELECT count(*), total(at), min(at), max(at), total(volume), total(CAST(open AS REAL)),"
    " total(CAST(high AS REAL)), total(CAST(low AS REAL)), total(CAST(close AS REAL)),"
    " total(length(source)), (SELECT count(*) FROM withdrawn w WHERE w.venue = b.venue"
    " AND w.symbol = b.symbol AND w.span = b.span) FROM bar b"
    " WHERE venue = ? AND symbol = ? AND span = ?"
)
_SAVE_EVERY = 250  #: lines re-judged between saves, so a run cut short keeps its work


def _rules() -> str:
    """The store rules' code as one key: the files that judge a bar, hashed, so that a change
    to any of them re-judges every line (C7)."""
    digest = hashlib.sha256()
    for module in (store, store_parts, store_scope, venues, lines, sys.modules[__name__]):
        with Path(str(module.__file__)).open("rb") as source:
            digest.update(hashlib.file_digest(source, "sha256").digest())
    return digest.hexdigest()


def _fingerprint(path: Path, venue: str, symbol: str, span: str) -> list[float]:
    """A held line's rows of the span the audit reads (the five-minute's, else the daily's),
    summed in the database, read only."""
    read = FIVE if span == FIVE else DAILY
    with closing(
        sqlite3.connect(f"{files(path)[read].as_uri()}?mode=ro", uri=True, timeout=WAIT)
    ) as db:
        return list(db.execute(_PRINT, (venue, symbol, read)).fetchone())


def audit(path: Path) -> str:
    """Every line and ticker the store (its short database at path) holds, re-checked
    re-judged: one line of counts and faults by kind, the worst three lines named. A line
    whose held rows and whose rules' code are as the last audit left them is not read again:
    its counts and faults are kept beside the store, in `audit_lines.json`. The same rows are
    judged once a run, however many spans or databases name them (21 December: 23,250 names judged
    in three hours, of only 7,110 distinct reads, and the job was ended unfinished)."""
    keys: list[tuple[str, str, str]] = []
    for file in files(path).values():
        with closing(sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True, timeout=WAIT)) as held:
            keys += held.execute("SELECT venue, symbol, span FROM held ORDER BY 1, 2, 3")
    memory, rules = path.with_name("audit_lines.json"), _rules()
    kept = _recalled(memory, rules)
    total, kinds, worst, judged = 0, Counter[str](), Counter[str](), 0
    read: dict[tuple[str, str, bool], list[Any]] = {}  #: what this run knows of the same rows
    for venue, symbol, span in keys:
        name, rows = f"{venue}|{symbol}|{span}", (venue, symbol, span == FIVE)
        if rows not in read:  # every span but the five-minute's is judged on the daily bars
            now = _fingerprint(path, venue, symbol, span)
            if name not in kept or kept[name][0] != now:
                kept[name] = [now, *_audited(path, venue, symbol, span)]
                judged += 1
                if judged % _SAVE_EVERY == 0:
                    _keep(memory, rules, kept)
            read[rows] = kept[name]
        kept[name] = read[rows]
        _, count, found = kept[name]
        total += count
        kinds.update(re.sub(r"\s+", " ", re.sub(r"[\d.:-]+", "", what)).strip() for what in found)
        worst[f"{symbol} on {venue} ({span})"] = len(found)
    _keep(memory, rules, kept)
    named = ", ".join(f"{k} {n}" for k, n in worst.most_common(3) if n) or "none"
    by_kind = "; ".join(f"{n} {k}" for k, n in kinds.most_common()) or "none"
    return (
        f"bars audit: {len(keys)} lines, {total} bars, {sum(kinds.values())} faults"
        f" ({by_kind}); worst: {named}"
    )


def _keep(memory: Path, rules: str, kept: dict[str, Any]) -> None:
    """Save each line's fingerprint, count and faults under the rules' key."""
    with memory.open("w", encoding="utf-8") as saved:  # a cut write is no memory, see _recalled
        json.dump({"rules": rules, "lines": kept}, saved)


def _recalled(memory: Path, rules: str) -> dict[str, Any]:
    """What the last audit kept under these rules; a missing, unreadable or misshapen file is
    no memory, so every line is judged afresh."""
    try:
        with memory.open(encoding="utf-8") as opened:
            old = json.load(opened)
        lines_kept = old["lines"] if old["rules"] == rules else {}
        if not all(isinstance(v, list) and len(v) == 3 for v in lines_kept.values()):
            return {}
        return dict(lines_kept)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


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
    close, raises `Unknown`, never green. A source's price is read in the unit the broker's
    newest kept listing gives the line (100: pence), or in its currency if none is kept."""
    kept = [x for x in (data / "desk" / listing.KEPT).glob("*.json") if x.stem <= str(day)]
    listed = listing._load(max(kept), LINES)[1] if kept else {}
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
        elif abs(Decimal(value) / getattr(listed.get(symbol), "magnifier", 1) / held - 1) > AGREE:
            red.append(f"{symbol} {day} store {held} against {source} {value}")
    if red:
        raise Broken(f"canary RED: {'; '.join(red)}")
    if blind:
        raise Unknown(
            f"no second opinion for {day}: no store close of {', '.join(sorted(set(blind)))}"
        )
    return f"canary green: {len({symbol for symbol, _, _ in told})} lines agree on {day}"


if __name__ == "__main__":
    live = Path(os.environ.get("KESTREL2_DATA") or sys.exit("audit: KESTREL2_DATA is unset")) / LIVE
    if sys.argv[1:] != ["--audit"]:
        sys.exit("usage: KESTREL2_DATA=<data folder> python -m desk.audit --audit")
    if not all(file.is_file() for file in files(live).values()):
        sys.exit(f"bars --audit: no store at {live}")
    sys.stdout.write(f"{audit(live)}\n")
