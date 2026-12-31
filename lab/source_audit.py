"""source_audit - WHERE THE NIGHT'S DAILY BARS CAME FROM (RB-1181, O901): of each venue's shares
and funds, how many of the last ended session's bars are the broker's. Green is 98 in 100 or
more with every other bar explained by the broker's own refusal (desk/fallbacks.py). The copies
with dividends in are the archive's by rule and are not counted.
It also says, and does not judge, how many bars of the last 30 sessions are still to be asked for.
`python -m lab.source_audit` counts the research list and exits 1 when red; `AGAIN` asks the
broker again for the research list's last month of free days (`desk.backfill.again`)."""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from desk import audit as checks
from desk import backfill, bars, fallbacks, history, venues
from desk.lines import Line

BROKER_SHARE = (
    98  #: of 100 lines, those whose night's bar must be the broker's (RB-1181's done-when)
)
EXCEPTIONS_SAID = 10  #: exceptions named in the line; the rest are counted
SESSIONS_BACK = 30  #: sessions whose free bars with no refusal are counted (RB-1181)


def _sources(path: Path, line: Line) -> dict[date, bars.Source]:
    try:
        return bars.by_day(path, line)
    except (LookupError, FileNotFoundError):  # a line never written holds nothing
        return {}


def _unheard(why: str) -> bool:
    """Whether the words kept say the broker was not asked or not heard: that is no refusal."""
    return history.GATEWAY_AWAY in why or history.HISTORY_SILENCE in why


def _some(names: Sequence[str]) -> str:
    more = f" and {len(names) - EXCEPTIONS_SAID} more" if len(names) > EXCEPTIONS_SAID else ""
    return "; ".join(names[:EXCEPTIONS_SAID]) + more


def _venue(
    path: Path,
    sessions: Sequence[date],
    lines: Sequence[Line],
    refused: dict[tuple[str, str, str], str],
) -> tuple[bool, str]:
    """One venue's count for the last of the sessions, and whether it passes; then what of all
    the sessions is free with no refusal, which is only said."""
    session = sessions[-1]
    by_line = {line.symbol: _sources(path, line) for line in lines}
    held = {symbol: days.get(session) for symbol, days in by_line.items()}
    brokers = sum(source == bars.Source.IBKR for source in held.values())
    none = [symbol for symbol, source in held.items() if source is None]
    free = [s for s, source in held.items() if source not in (None, bars.Source.IBKR)]
    keys = {s: (s, lines[0].venue, str(session)) for s in free}
    explained = [f"{s}: {refused[keys[s]]}" for s in free if keys[s] in refused]
    silent = [s for s in free if keys[s] not in refused]
    for symbol in none:  # no bar from any source: explained only by the broker's own refusal
        key = (symbol, lines[0].venue, str(session))
        explained += [f"{symbol}: no bar, {refused[key]}"] if key in refused else []
        silent += [] if key in refused else [symbol]
    share = 100 * brokers / len(lines)
    said = f"{session} {lines[0].venue}: {brokers} of {len(lines)} daily bars from IBKR, "
    said += f"{share:.1f} in 100, {len(none)} with no bar"
    said += f", no refusal on record: {_some(silent)}" if silent else ""
    said += f", not the broker's: {_some(explained)}" if explained else ""
    unasked = [
        sum(
            days.get(day) not in (None, *checks.BROKERS)
            and (symbol, lines[0].venue, str(day)) not in refused
            for day in sessions
        )
        for symbol, days in by_line.items()
    ]
    said += f"; {lines[0].venue} last {len(sessions)} sessions: {sum(unasked)} free bars "
    said += f"with no refusal on record, on {sum(map(bool, unasked))} lines"
    return share >= BROKER_SHARE and not silent, said


def audit(path: Path, day: date, lines: Sequence[Line]) -> tuple[bool, str]:
    """Whether every venue of the lines passes for its last session before day, and the count in
    words, from the history database at path."""
    counted = [x for x in lines if not x.adjusted]
    refused = {
        (row["symbol"], row["venue"], row["day"]): "; ".join(row["why"])
        for row in fallbacks.read(path)
        if not _unheard(" ".join(row["why"]))
    }
    results = []
    for venue in sorted({x.venue for x in counted}):
        sessions = venues.sessions(venue, day - timedelta(60), day - timedelta(1))
        ours = [x for x in counted if x.venue == venue]
        results.append(_venue(path, sessions[-SESSIONS_BACK:], ours, refused))
    green = bool(results) and all(passed for passed, _ in results)
    said = " | ".join(words for _, words in results)
    return green, f"FRESH-DATA {'green' if green else 'RED'}: {said}"


def main(home: Path, now: datetime, wanted: Sequence[str]) -> int:
    """THE COMMAND over the research list: nothing wanted counts it (exit 1 when red); `AGAIN`
    asks the broker again for its free days, the copies with dividends in left to the archive."""
    from lab.universe import UNIVERSE  # here: universe says this audit in its night's line

    if list(wanted) == ["AGAIN"]:
        return backfill.again(home, now, [x for x in UNIVERSE if not x.adjusted])
    if wanted:
        raise ValueError(f"AGAIN or nothing is asked for, not {list(wanted)}")
    green, said = audit(home / bars.LIVE, now.date(), UNIVERSE)
    sys.stdout.write(said + "\n")
    return 0 if green else 1


if __name__ == "__main__":
    DATA = Path(os.environ.get("KESTREL2_DATA") or sys.exit("source_audit: no KESTREL2_DATA"))
    sys.exit(main(DATA, datetime.now(UTC), sys.argv[1:]))
