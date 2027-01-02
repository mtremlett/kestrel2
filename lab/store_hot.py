"""store_hot - IS THE STORE HOT: for every line the store holds, traded or only studied, does
each span it holds have the bar of its venue's last ended session? One read-only command, no
vendor asked, nothing written. It says how many cells are short by span and exits 1 unless none
is. A line short on every span it holds, its daily a set number of sessions behind and neither
traded nor watched, is listed apart with its reason (no source has priced it), never counted
fresh nor short; so is a line whose venue has no calendar."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from collections import Counter, defaultdict
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from desk import audit, bars, keeper, lines, quality, store_depth, store_fill, venues
from desk.lines import TRADED, WATCHED
from desk.quality_kinds import GOLDEN, UNPRICED_SESSIONS, Finding, Kind
from desk.spans import DAILY
from lab.source_audit import BROKER_SHARE

FILL_NOTES = "greenkeeper-store.json"  #: what the store fill kept of each ask, beside the store


def _held(live: Path) -> list[tuple[str, str, str]]:
    """Every venue, ticker and span either database has ever held a bar of, once, read only."""
    keys: set[tuple[str, str, str]] = set()
    for file in set(bars.files(live).values()):
        if not file.exists():
            raise FileNotFoundError(f"the store holds no database at {file}")
        with closing(
            sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True, timeout=bars.WAIT)
        ) as db:
            keys.update(db.execute("SELECT venue, symbol, span FROM held"))
    return sorted(keys)


def _unpriced(venue: str, symbol: str, shorts: dict[str, Finding], now: datetime) -> str | None:
    """Why a line short on every span it holds is listed apart, or None: its daily stale by
    UNPRICED_SESSIONS sessions or more, and the desk neither trades, watches nor guards it."""
    line, daily = audit.line_of(venue, symbol), shorts.get("daily")
    if daily is None or daily.kind is not Kind.STALE or daily.first is None:
        return None
    if line in TRADED or line in WATCHED or symbol in GOLDEN:
        return None
    behind = venues.sessions(venue, daily.first + timedelta(1), quality._last_session(line, now))
    return f"no source priced it since {daily.first}" if len(behind) >= UNPRICED_SESSIONS else None


def _session(venue: str, symbol: str, now: datetime) -> date:
    """The venue's last ended session for a line."""
    return quality._last_session(audit.line_of(venue, symbol), now)


def _asked(notes: dict[str, dict[str, dict[str, str]]], cell: str, session: date) -> str:
    """What the store fill last did about a short cell since its session `session` ended."""
    for kind, said in (("refused", "asked and refused"), ("quiet", "asked and answered no bar")):
        if (row := notes.get(kind, {}).get(cell)) and row["on"] >= session.isoformat():
            return f"{said} on {row['on']}: {row['why']}"
    return f"not asked since {session}"


def _shallow(live: Path, now: datetime) -> str:
    """The short spans whose first held bar is later than the furthest day their source holds
    (a listing later than that day judged from its first daily bar), counted by span and the
    first few named with both days; told, never a failure. A weekend is no shortfall."""
    total, late, named = 0, Counter[str](), []
    for (venue, symbol), got in sorted(store_fill.firsts(live.parent, (DAILY,)).items()):
        daily, known = got.pop(DAILY, None), venue in venues.RULES
        total += len(got) if known else 0
        owed = store_depth.owed_back(got, now.date()) if known else {}
        for span, (furthest, held) in sorted(owed.items()):
            start = max(furthest, daily) if daily else furthest
            if start < held and venues.sessions(venue, start, held - timedelta(1)):
                late[span] += 1
                named.append(f"{symbol}/{span} (from {held}, its source holds {start})")
    if not late:
        return ""
    counts = ", ".join(f"{s} {n}" for s, n in sorted(late.items()))
    shown = ", ".join(named[:5])
    return f"; {sum(late.values())} of {total} short spans too shallow ({counts}): {shown}"


def _middle(live: Path) -> str:
    """The short timeframes with sessions missing between their first and newest bar, counted
    by span and the first few named with how many and the first; a session the line has no
    daily bar for is no hole. Told, never a failure."""
    days: dict[tuple[str, str, str], set[date]] = defaultdict(set)
    sql = (  # a daily bar's `at` is its day's ordinal, an intraday one's its epoch seconds
        "SELECT venue, symbol, span, CASE WHEN span = ? THEN at ELSE at / 86400 + ? END AS day"
        " FROM bar WHERE span IN (%s) GROUP BY 1, 2, 3, 4"
    )
    origin = date(1970, 1, 1).toordinal()
    spans = (DAILY, *store_depth.HELD_BACK)
    for name in (bars.LIVE, bars.HISTORY):
        with closing(sqlite3.connect(f"{(live.parent / name).as_uri()}?mode=ro", uri=True)) as db:
            for venue, symbol, span, day in db.execute(
                sql % ",".join("?" * len(spans)), (DAILY, origin, *spans)
            ):
                days[(venue, symbol, span)].add(date.fromordinal(day))
    total, late, named = 0, Counter[str](), []
    for (venue, symbol, span), held in sorted(days.items()):
        if span == DAILY or venue not in venues.RULES:
            continue
        total += 1
        traded = days.get((venue, symbol, DAILY), set())
        gone = [
            d for d in venues.sessions(venue, min(held), max(held)) if d not in held and d in traded
        ]
        if gone:
            late[span] += 1
            named.append(f"{symbol}/{span} ({len(gone)} missing, first {gone[0]})")
    if not late:
        return ""
    counts = ", ".join(f"{s} {n}" for s, n in sorted(late.items()))
    shown = ", ".join(named[:5])
    n = sum(late.values())
    return f"; {n} of {total} short spans with sessions missing mid-history ({counts}): {shown}"


def _brokers(live: Path, now: datetime, held: list[tuple[str, str, str]]) -> str:
    """When a held daily bar of its venue's last ended session is not the broker's: how many are,
    of how many, and the first few that are not. The archive's by rule are not counted."""
    file = bars.files(live)[DAILY]
    sql = "SELECT venue, symbol, at, source FROM bar WHERE span = ? AND at >= ?"
    since = (now.date() - timedelta(30)).toordinal()
    with closing(sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True, timeout=bars.WAIT)) as db:
        got = {(v, y, at): source for v, y, at, source in db.execute(sql, (DAILY, since))}
    ruled = {(x.venue, x.symbol) for x in (lines.POUND, *lines.ADJUSTED)}
    brokers = {source.value for source in audit.BROKERS}
    of, rest = 0, []
    for venue, symbol, span in held:
        if span != DAILY or venue not in venues.RULES or (venue, symbol) in ruled:
            continue
        if source := got.get((venue, symbol, _session(venue, symbol, now).toordinal())):
            of += 1
            if source not in brokers:
                rest.append(symbol)
    if not rest:
        return ""
    return (
        f"; broker gave {of - len(rest)} of {of} daily bars of the last session"
        f" ({BROKER_SHARE} in 100 wanted), not the broker's: {', '.join(rest[:5])}"
    )


def _no_trade(live: Path) -> str:
    """The daily bars not from the broker with no trade while the days held either side both
    traded, counted and the first few named with their dates; told, never a failure."""
    file = bars.files(live)[DAILY]
    sql = (
        "SELECT venue, symbol, at, source FROM (SELECT venue, symbol, at, source, volume,"
        " lag(volume) OVER line AS before, lead(volume) OVER line AS after FROM bar WHERE span = ?"
        " WINDOW line AS (PARTITION BY venue, symbol ORDER BY at))"
        " WHERE volume = 0 AND before > 0 AND after > 0 ORDER BY symbol, venue, at"
    )
    brokers = {source.value for source in audit.BROKERS}
    with closing(sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True, timeout=bars.WAIT)) as db:
        found = [
            f"{symbol} {date.fromordinal(at)}"
            for venue, symbol, at, source in db.execute(sql, (DAILY,))
            if source not in brokers and venue in venues.RULES  # no closing time: left out
        ]
    if not found:
        return ""
    shown = ", ".join(found[:5])
    return f"; {len(found)} free-source days with no trade between traded days: {shown}"


def report(live: Path, now: datetime) -> tuple[str, bool]:
    """The store's one line and whether it is hot: cells short by span, the first few named with
    what the store fill last did about each, the lines listed apart with their reasons."""
    try:
        text = (live.parent / FILL_NOTES).read_text("utf-8")  # bounded: a row a line and span
        notes = json.loads(text)
    except FileNotFoundError:
        notes = {}  # the fill has not run: every short cell reads 'not asked'
    cells, empty, short = 0, 0, defaultdict[tuple[str, str], dict[str, Finding]](dict)
    apart: dict[str, str] = {}
    held = [row for row in _held(live) if row[0] != venues.NONSTOP]  # no closing time: left out
    for venue, symbol, span in held:
        if not venues.known(venue):
            apart[symbol] = f"no calendar for venue {venue}"
            continue
        cells += 1
        why = quality.behind(live, audit.line_of(venue, symbol), span, now)
        if why is not None and why.kind is Kind.GAP:
            empty += 1  # a held row with no bar in it is told apart, never short
        elif why is not None:
            short[(venue, symbol)][span] = why
    for (venue, symbol), shorts in sorted(short.items()):
        spans = {s for v, y, s in held if (v, y) == (venue, symbol)}
        if spans == set(shorts) and (unpriced := _unpriced(venue, symbol, shorts, now)):
            apart[symbol] = unpriced
            del short[(venue, symbol)]
    by_span = Counter(span for shorts in short.values() for span in shorts)
    first = [
        f"{y}/{s} ({w}; fill: {_asked(notes, f'{v}/{y}/{s}', _session(v, y, now))})"
        for (v, y), ss in sorted(short.items())
        for s, w in ss.items()
    ][:5]
    said = (
        f"store hot: {sum(by_span.values())} of {cells} held cells short"
        + (f" ({', '.join(f'{s} {n}' for s, n in sorted(by_span.items()))})" if by_span else "")
        + (f"; first: {', '.join(first)}" if first else "")
        + (f"; {empty} empty" if empty else "")
        + _brokers(live, now, held)
        + _shallow(live, now)
        + _middle(live)
        + _no_trade(live)
        + "".join(f"; apart: {y}, {w}" for y, w in sorted(apart.items()))
    )
    return said, not by_span


if __name__ == "__main__":
    said, hot = report(Path(os.environ["KESTREL2_DATA"]) / keeper.HOT, datetime.now(UTC))
    sys.stdout.write(said + "\n")
    sys.exit(0 if hot else 1)
