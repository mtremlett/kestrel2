"""source_audit - WHERE THE NIGHT'S DAILY BARS CAME FROM (RB-1181, O901): of each venue's shares
and funds, how many of the last ended session's bars are the broker's. Green is BROKER_SHARE in 100 or
more with every other bar explained by the broker's own refusal (desk/fallbacks.py). The copies
with dividends in, the indexes and the currencies are the archive's by rule and are not counted.
`python -m lab.source_audit` counts the research list and exits 1 when red."""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from desk import bars, fallbacks, venues
from desk.lines import Line

BROKER_SHARE = (
    98  #: of 100 lines, those whose night's bar must be the broker's (RB-1181's done-when)
)
EXCEPTIONS_SAID = 10  #: exceptions named in the line; the rest are counted


def _source(path: Path, line: Line, day: date) -> bars.Source | None:
    try:
        return bars.by_day(path, line).get(day)
    except (LookupError, FileNotFoundError):  # a line never written holds nothing
        return None


def _some(names: Sequence[str]) -> str:
    more = f" and {len(names) - EXCEPTIONS_SAID} more" if len(names) > EXCEPTIONS_SAID else ""
    return "; ".join(names[:EXCEPTIONS_SAID]) + more


def _venue(
    path: Path, session: date, lines: Sequence[Line], refused: dict[tuple[str, str], str]
) -> tuple[bool, str]:
    """One venue's count for the session, and whether it passes."""
    held = {line.symbol: _source(path, line, session) for line in lines}
    brokers = sum(source == bars.Source.IBKR for source in held.values())
    none = [symbol for symbol, source in held.items() if source is None]
    free = [s for s, source in held.items() if source not in (None, bars.Source.IBKR)]
    explained = [
        f"{s}: {refused[s, lines[0].venue]}" for s in free if (s, lines[0].venue) in refused
    ]
    silent = [s for s in free if (s, lines[0].venue) not in refused]
    share = 100 * brokers / len(lines)
    said = f"{session} {lines[0].venue}: {brokers} of {len(lines)} daily bars from IBKR, "
    said += f"{share:.1f} in 100, {len(none)} with no bar"
    said += f", no refusal on record: {_some(silent)}" if silent else ""
    said += f", not the broker's: {_some(explained)}" if explained else ""
    return share >= BROKER_SHARE and not silent, said


def audit(path: Path, day: date, lines: Sequence[Line]) -> tuple[bool, str]:
    """Whether every venue of the lines passes for its last session before day, and the count in
    words, from the history database at path."""
    counted = [
        x for x in lines if not x.adjusted and not x.symbol.startswith("^") and "=" not in x.symbol
    ]
    refused = {
        (row["symbol"], row["venue"]): "; ".join(row["why"])
        for row in fallbacks.read(path)
        if row["day"] >= str(day - timedelta(7))
    }
    results = []
    for venue in sorted({x.venue for x in counted}):
        session = venues.sessions(venue, day - timedelta(14), day - timedelta(1))[-1]
        ours = [x for x in counted if x.venue == venue]
        results.append(_venue(path, session, ours, refused))
    green = bool(results) and all(passed for passed, _ in results)
    said = " | ".join(words for _, words in results)
    return green, f"FRESH-DATA {'green' if green else 'RED'}: {said}"


if __name__ == "__main__":
    from lab.universe import UNIVERSE  # here: universe says this audit in its night's line

    DATA = Path(os.environ.get("KESTREL2_DATA") or sys.exit("source_audit: no KESTREL2_DATA"))
    GREEN, SAID = audit(DATA / bars.LIVE, datetime.now(UTC).date(), UNIVERSE)
    sys.stdout.write(SAID + "\n")
    sys.exit(0 if GREEN else 1)
