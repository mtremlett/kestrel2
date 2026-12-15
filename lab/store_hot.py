"""store_hot - IS THE STORE HOT: for every line the store holds, traded or only studied, does
each span it holds have the bar of its venue's last ended session? One read-only command, no
vendor asked, nothing written. It says how many cells are short by span and exits 1 unless none
is. A line short on every span it holds, its daily a set number of sessions behind and neither
traded nor watched, is listed apart with its reason (no source has priced it), never counted
fresh nor short; so is a line whose venue has no calendar."""

from __future__ import annotations

import os
import sqlite3
import sys
from collections import Counter, defaultdict
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import audit, bars, keeper, quality, venues
from desk.lines import TRADED, WATCHED
from desk.quality_kinds import GOLDEN, UNPRICED_SESSIONS, Finding, Kind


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


def report(live: Path, now: datetime) -> tuple[str, bool]:
    """The store's one line and whether it is hot: cells short by span, the first few named, the
    lines listed apart with their reasons."""
    cells, empty, short = 0, 0, defaultdict[tuple[str, str], dict[str, Finding]](dict)
    apart: dict[str, str] = {}
    held = _held(live)
    for venue, symbol, span in held:
        if venue not in venues.RULES:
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
    first = [f"{y}/{s} ({w})" for (_, y), ss in sorted(short.items()) for s, w in ss.items()][:5]
    said = (
        f"store hot: {sum(by_span.values())} of {cells} held cells short"
        + (f" ({', '.join(f'{s} {n}' for s, n in sorted(by_span.items()))})" if by_span else "")
        + (f"; first: {', '.join(first)}" if first else "")
        + (f"; {empty} empty" if empty else "")
        + "".join(f"; apart: {y}, {w}" for y, w in sorted(apart.items()))
    )
    return said, not by_span


if __name__ == "__main__":
    said, hot = report(Path(os.environ["KESTREL2_DATA"]) / keeper.HOT, datetime.now(UTC))
    sys.stdout.write(said + "\n")
    sys.exit(0 if hot else 1)
