"""audit - THE STORE'S READ-ONLY AUDIT: every line and ticker the two databases hold,
re-checked through the checks that let its bars in, in one line of counts and faults by kind;
and, for the pre-flight before the open, each price database whole by SQLite's own check."""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import re
import sqlite3
import sys
import time
import types
from collections import Counter
from collections.abc import Callable, Collection, Sequence
from contextlib import closing
from dataclasses import asdict, fields, is_dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import (
    bars,
    bars_parts,
    fallbacks,
    history,
    lines,
    store,
    store_parts,
    store_scope,
    venues,
)
from desk.bars import DAILY, EPOCH, FIVE, HISTORY, LIVE, WAIT, checked, daily, files, five
from desk.bars_parts import named as store_wait
from desk.collector import prices
from desk.lines import LINES, Line
from desk.snapshot import DATABASES
from desk.store import AGREE
from desk.store import _clean as cleaned


def line_of(venue: str, symbol: str) -> Line:
    """The line a held ticker is: the polled one with its facts, else a plain one."""
    return lines.held(venue, symbol)


def _audited(
    path: Path, venue: str, symbol: str, span: str, refused: Collection[str] = ()
) -> tuple[int, list[str], int]:
    """One held line and span through the checks that let its bars in: bars, faults, and daily
    bars older than the calendar (no rule judges them); a polled line on its own facts."""
    if not venues.known(venue):
        return 0, [f"no calendar for venue {venue}"], 0
    line = line_of(venue, symbol)
    if span == FIVE:
        every = five(path, line, EPOCH, datetime(9999, 12, 31, tzinfo=UTC))
        return len(every), checked(line, every)[1], 0
    all_days = daily(path, line)
    every_day = [b for b in all_days if b.day.year >= venues.SESSION_YEARS.start]
    end = max((b.day for b in every_day), default=date.today()) + timedelta(1)
    kept, faults = cleaned(line, every_day, end, end)
    told = [f.what for f in faults] + _spliced(path, line, kept) + _dollar_days(path, line, kept)
    told += _untraded(path, line, kept) + _unasked(path, line, all_days, refused)
    return len(all_days), told, len(all_days) - len(every_day)


def _dollar_days(path: Path, line: Line, kept: list[store.Bar]) -> list[str]:
    """Each day the store's own judge (`store_parts.pound_days`) names a pound line's dollar day:
    a move by that day's pound rate that the line does not record. Nothing is changed."""
    try:
        rates = {b.day: b.close for b in bars.daily(path, lines.POUND)}
    except LookupError:  # a store that never held the pound rate has no day to judge by
        return []
    named = set(store_parts.pound_days(line, kept, rates))
    return [
        f"{after.day}: close moved {after.close / before.close - 1:.0%} from {before.day}, by "
        f"that day's pound rate {rates[after.day]}: a day kept in dollars, not a pound price"
        for before, after in zip(kept, kept[1:], strict=False)
        if after.day in named
    ]


SPLICE = Decimal("0.25")  #: a plain line's one-day move past this where its source changes


def _spliced(path: Path, line: Line, kept: list[store.Bar]) -> list[str]:
    """Each day a plain line's close moved over a quarter from the day before where the two
    days' bars came from different sources (adjusted rows of one beside traded rows of
    another), naming the day and both sources; a move the line records as real is not."""
    if line.leverage != 1:
        return []
    source, real = bars.by_day(path, line), {d for d, _ in line.real_moves}
    told = []
    for before, after in zip(kept, kept[1:], strict=False):
        was, now = source[before.day], source[after.day]
        move = after.close / before.close - 1
        if was != now and abs(move) > SPLICE and after.day not in real:
            told.append(
                f"{after.day}: close moved {move:.0%} from {before.day} where its source "
                f"changes from {was.value} to {now.value}: a splice, not a market move"
            )
    return told


#: the sources whose daily bars are the broker's own, as `bars.Source` names them
BROKERS = (bars.Source.IBKR, bars.Source.IBKR_STORE, bars.Source.IBKR_DAILY)


def _untraded(path: Path, line: Line, kept: list[store.Bar]) -> list[str]:
    """Each day not from the broker that shows no trade while the held days either side of it
    both traded: a price nobody traded, named with its date and close. Nothing is changed."""
    source = bars.by_day(path, line)
    return [
        f"{day.day}: close {day.close} with no trade between two traded days,"
        f" from {source[day.day].value}"
        for before, day, after in zip(kept, kept[1:], kept[2:], strict=False)
        if not day.volume and before.volume and after.volume and source[day.day] not in BROKERS
    ]


BROKER_FIRST = date(
    2026, 12, 30
)  #: from this day a free price needs the broker's refusal (RB-1181)


def _unasked(
    path: Path, line: Line, held: Sequence[store.Bar], refused: Collection[str]
) -> list[str]:
    """Each day from `BROKER_FIRST` on that a share or fund of either market holds from a free
    source with no refusal of the broker kept for it. Nothing is changed. Left out, as the
    archive's by rule: each series the master records so, and a copy with dividends in, known by
    the tag the desk itself writes."""
    by_rule = {
        (x.venue, x.symbol)
        for x in (lines.POUND, *lines.REFERENCE, *lines.ARCHIVE_SERIES, *lines.EVERY_DAY_SERIES)
    }
    copied = line.symbol.removesuffix(lines.TAG) != line.symbol
    if copied or (line.venue, line.symbol) in by_rule:
        return []
    source = bars.by_day(path, line)
    return [
        f"{bar.day}: from the free source and the broker never refused the day"
        for bar in held
        if bar.day >= BROKER_FIRST
        and source[bar.day] not in BROKERS
        and str(bar.day) not in refused
    ]


def _refusals(path: Path) -> dict[tuple[str, str], set[str]]:
    """Each line's days the broker was asked for and did not give, in its own words, as kept
    beside the database; no file is no refusal, nor are words that it was not asked or heard."""
    found: dict[tuple[str, str], set[str]] = {}
    for row in fallbacks.read(path):
        if any(
            why.lower().startswith("ibkr")
            and history.GATEWAY_AWAY not in why
            and history.HISTORY_SILENCE not in why
            for why in row["why"]
        ):
            found.setdefault((row["venue"], row["symbol"]), set()).add(row["day"])
    return found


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
_BUDGET_SECONDS = 9000  #: the command stops judging at 2.5 hours, before its 3-hour kill


_JUDGED = (store, store_parts, store_scope, venues, bars, bars_parts)  #: what judging reaches


def _names(code: types.CodeType) -> set[str]:
    """Every name a piece of code uses, its nested functions' too."""
    found = set(code.co_names)
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            found |= _names(const)
    return found


def _plain(value: Any) -> Any:
    """The function under a static or class method or a cache wrapper, else the value as given."""
    value = value.__func__ if isinstance(value, staticmethod | classmethod) else value
    while hasattr(value, "__wrapped__"):
        value = value.__wrapped__
    return value


def _members(cls: type) -> list[Any]:
    """Every function a class holds, a static or class method's and a property's too."""
    found = []
    for value in vars(cls).values():
        found += (
            [f for f in (value.fget, value.fset, value.fdel) if f]
            if isinstance(value, property)
            else [_plain(value)]
        )
    return [f for f in found if inspect.isfunction(f)]


def _shown(value: Any, todo: list[Any]) -> str:
    """A constant as stable text: a set sorted, a function inside it queued and shown by name,
    never an object's address."""
    value = _plain(value)
    if inspect.isfunction(value):
        todo.append(value)
        return f"{value.__module__}.{value.__qualname__}"
    if is_dataclass(value) and not isinstance(value, type):
        return type(value).__name__ + _shown([getattr(value, f.name) for f in fields(value)], todo)
    if isinstance(value, dict):
        return (
            "{" + ",".join(f"{_shown(k, todo)}:{_shown(v, todo)}" for k, v in value.items()) + "}"
        )
    if isinstance(value, frozenset | set):
        return "{" + ",".join(sorted(_shown(v, todo) for v in value)) + "}"
    if isinstance(value, list | tuple):
        return "(" + ",".join(_shown(v, todo) for v in value) + ")"
    return str(value)


def _judging_code(modules: tuple[Any, ...], roots: tuple[Any, ...]) -> str:
    """The source of the roots and of every function or class of the modules they reach name by
    name, and every upper-case number those name: an edit beside that code moves no key."""
    seen: dict[str, str] = {}
    numbers: dict[str, str] = {}
    todo = list(roots)
    while todo:
        item = _plain(todo.pop())
        if (key := f"{item.__module__}.{item.__qualname__}") in seen:
            continue
        own = [item] if inspect.isfunction(item) else _members(item)
        held = [*(vars(item).items() if inspect.isclass(item) else ())]
        held = [
            (n, v)
            for n, v in held
            if not n.startswith("__") and not callable(_plain(v)) and type(v) is not property
        ]
        given = [(f.__defaults__, f.__kwdefaults__) for f in own] + held
        seen[key] = inspect.getsource(item) + _shown(given, todo)
        for name in set().union(*(_names(v.__code__) for v in own)):
            for module in modules:
                value = _plain(vars(module).get(name))
                if inspect.isfunction(value) or inspect.isclass(value):
                    todo += [value] if value.__module__ == module.__name__ else []
                elif name.isupper() and value is not None:
                    numbers[f"{module.__name__}.{name}"] = _shown(value, todo)
    return "".join(seen[k] for k in sorted(seen)) + repr(sorted(numbers.items()))


def _rules() -> str:
    """The code that judges a bar as one key; an edit beside it keeps each line (`_fingerprint`)."""
    judging = (
        _audited,
        _spliced,
        _dollar_days,
        _untraded,
        _unasked,
        store_parts.pound_days,
        cleaned,
        checked,
        bars.by_day,
    )
    digest = hashlib.sha256(_judging_code(_JUDGED, judging).encode())
    digest.update(f"{AGREE}{SPLICE}{BROKERS}{store_parts.POUND_DAY}{BROKER_FIRST}".encode())
    digest.update(f"{[x.symbol for x in lines.ARCHIVE_SERIES]}".encode())
    return digest.hexdigest()


def _fingerprint(path: Path, venue: str, symbol: str, span: str) -> list[Any]:
    """A held line's rows of the span audited, summed in the database, and its master facts."""
    file = files(path)[read := FIVE if span == FIVE else DAILY]
    own = json.dumps(
        asdict(line_of(venue, symbol)),
        default=lambda v: sorted(map(str, v)) if isinstance(v, frozenset) else str(v),
    )
    with (
        store_wait(file, WAIT),
        closing(sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True, timeout=WAIT)) as db,
    ):
        return [*db.execute(_PRINT, (venue, symbol, read)).fetchone(), own]


def _holders(path: Path) -> dict[tuple[str, str, str], set[str]]:
    """Each line and span the two databases list, with the names of the databases that list it:
    a five-minute line held in both is one key, so it is judged and counted once."""
    holders: dict[tuple[str, str, str], set[str]] = {}
    for file in files(path).values():
        with (
            store_wait(file, WAIT),
            closing(sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True, timeout=WAIT)) as held,
        ):
            for key in held.execute("SELECT venue, symbol, span FROM held ORDER BY 1, 2, 3"):
                holders.setdefault(key, set()).add(file.name)
    return holders


def audit(path: Path, stop: Callable[[], bool] = lambda: False) -> str:
    """Every line and ticker the store (its short database at path) holds, re-judged: one line of
    counts and faults by kind, the worst three named. Once `stop()` is true no further line is
    judged: the answers kept stay kept, and the line says how many are not yet answered. A line
    whose rows, facts and rules' code stand as the last audit left them is not read again:
    its counts and faults are kept beside the store, in `audit_lines.json`."""
    holders = _holders(path)
    memory, rules = path.with_name("audit_lines.json"), _rules()
    kept = _recalled(memory, rules)
    refusals = _refusals(path)
    total, kinds, worst, judged = 0, Counter[str](), Counter[str](), 0
    by_db: Counter[str] = Counter()
    skipped = unanswered = older = 0
    for (venue, symbol, span), names in holders.items():
        held_in = " and ".join(n for n in (LIVE, HISTORY) if n in names)
        skipped += (unjudged := span not in (DAILY, FIVE))
        if unjudged and venues.known(venue):  # told, never judged: nothing of it is read
            continue
        name, now = f"{venue}|{symbol}|{span}", _fingerprint(path, venue, symbol, span)
        refused = sorted(refusals.get((venue, symbol), ()))
        now.append(refused)  # a refusal kept since judges the line again
        if name not in kept or kept[name][0] != now:
            if stop():  # out of time: this line waits for the next run
                unanswered += 1
                continue
            kept[name] = [now, *_audited(path, venue, symbol, span, refused)]
            judged += 1
            if judged % _SAVE_EVERY == 0:
                _keep(memory, rules, kept)
        _, count, found, before = kept[name]
        total, older = total + count, older + before
        kinds.update(re.sub(r"\s+", " ", re.sub(r"[\d.:-]+", "", what)).strip() for what in found)
        by_db[held_in] += len(found)
        worst[f"{symbol} on {venue} ({span})"] = len(found)
    _keep(memory, rules, kept)
    named = ", ".join(f"{k} {n}" for k, n in worst.most_common(3) if n) or "none"
    by_kind = "; ".join(f"{n} {k}" for k, n in kinds.most_common()) or "none"
    by_holder = "; ".join(f"{k} {n}" for k, n in by_db.most_common() if n) or "none"
    left = f"; {unanswered} lines not yet answered: NOT A WHOLE AUDIT" if unanswered else ""
    return (
        f"bars audit: {len(holders)} lines, {total} bars, {sum(kinds.values())} faults"
        f" ({by_kind}); worst: {named}; faults on the lines held in {by_holder};"
        f" {older} bars older than the calendar; {skipped} lines not audited{left}"
    )


def _keep(memory: Path, rules: str, kept: dict[str, Any]) -> None:
    """Save each line's fingerprint, count, faults under the rules' key (cut: see _recalled)."""
    memory.write_text(json.dumps({"rules": rules, "lines": kept}), encoding="utf-8")


def _recalled(memory: Path, rules: str) -> dict[str, Any]:
    """What the last audit kept under these rules; a missing, unreadable or misshapen file is
    no memory, so every line is judged afresh."""
    try:
        with memory.open(encoding="utf-8") as opened:
            old = json.load(opened)
        lines_kept = old["lines"] if old["rules"] == rules else {}
        ok = all(isinstance(v, list) and len(v) == 4 for v in lines_kept.values())
        return dict(lines_kept) if ok else {}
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
    """Each line the collector priced for `day` (`collector.prices`: in the line's currency) set
    beside the store's daily close: all within `store.AGREE` is one green line with the count;
    one apart, or refused as its unit is not known, raises `Broken` naming it; no second opinion,
    or a line with no store close, raises `Unknown`, never green."""
    told, refused = prices(data, day)
    if not told and not refused:
        raise Unknown(f"no second opinion for {day}: the collector priced no line")
    red, blind = refused, []
    for one in told:
        held = _close_of(data, one.subject, day)
        if held is None:
            blind.append(one.subject)
        elif abs(one.close / held - 1) > AGREE:
            red.append(f"{one.subject} {day} store {held} against {one.source} {one.close}")
    if red:
        raise Broken(f"canary RED: {'; '.join(red)}")
    if blind:
        raise Unknown(
            f"no second opinion for {day}: no store close of {', '.join(sorted(set(blind)))}"
        )
    return f"canary green: {len({one.subject for one in told})} lines agree on {day}"


if __name__ == "__main__":
    live = Path(os.environ.get("KESTREL2_DATA") or sys.exit("audit: KESTREL2_DATA is unset")) / LIVE
    if sys.argv[1:] != ["--audit"]:
        sys.exit("usage: KESTREL2_DATA=<data folder> python -m desk.audit --audit")
    if not all(file.is_file() for file in files(live).values()):
        sys.exit(f"bars --audit: no store at {live}")
    until = time.monotonic() + _BUDGET_SECONDS
    sys.stdout.write(f"{audit(live, lambda: time.monotonic() > until)}\n")
