"""store_dollars - every stretch of a pound fund the store's own scan finds kept in dollars,
asked of the broker again with a few sessions either side and made pounds, one command for all.
Never write bars a test night is about to be judged on; the code itself may land at any time."""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

from desk import bars, history, store_repair
from desk.lines import Line, held
from desk.store import Bar

Asked = tuple[date, date, list[Bar], set[date]]  #: a window, its answers, the stretch's days


def _asked(store: Path, line: Line, ask: store_repair.Ask) -> list[Asked]:
    """Each stretch of the line asked, FEW_SESSIONS wider each side; all in hand before a write."""
    days = [bar.day for bar in bars.daily(store, line)]
    found: list[Asked] = []
    for first, last in store_repair.dollar_stretches(store, line):
        start = days[max(days.index(first) - store_repair.FEW_SESSIONS, 0)]
        end = days[min(days.index(last) + store_repair.FEW_SESSIONS, len(days) - 1)]
        stretch = {d for d in days if first <= d <= last}
        found.append((start, end, list(ask(line, start, end)), stretch))
    return found


def _mend(store: Path, line: Line, ask: store_repair.Ask, write: bool) -> None:
    """One fund: every stretch tried before any is written, so a refusal leaves it whole; a
    stretch day neither answered nor turned into pounds refuses it. Each change is printed."""
    asked = _asked(store, line, ask)
    for start, end, answers, stretch in asked:
        trial = store_repair.repair(store, line, start, end, answers, dry=True, keep=True)
        left = stretch - {bar.day for bar in answers} - {day for day, _, _ in trial.changed}
        if left:
            days = ", ".join(map(str, sorted(left)))
            raise ValueError(f"{line.symbol}: {days} unanswered and not turned into pounds")
    verb = "CHANGED" if write else "WOULD CHANGE"
    for start, end, answers, _ in asked:
        done = store_repair.repair(store, line, start, end, answers, dry=not write, keep=True)
        for day, was, now in done.changed:
            sys.stdout.write(f"{verb} {line.symbol} {day}: {was} -> {now}\n")


def main(store: Path, argv: Sequence[str], ask: store_repair.Ask) -> int:
    """`[WRITE]`: every fund the scan names mended, or without the word told and left. 1 on any
    other word, a fund not mended (named), or one still in dollars after the write."""
    if list(argv) not in ([], ["WRITE"]):
        sys.stderr.write("USAGE: [WRITE]\n")
        return 1
    write, failed = bool(argv), 0
    for venue, symbol in store_repair.dollar_lines(store):
        try:
            _mend(store, held(venue, symbol), ask, write)
        except (ValueError, OSError, history.Busy) as err:
            sys.stderr.write(f"NOT REPAIRED {venue} {symbol}: {err}\n")
            failed = 1
    for venue, symbol in store_repair.dollar_lines(store) if write else ():
        sys.stderr.write(f"STILL IN DOLLARS {venue} {symbol}\n")
        failed = 1
    return failed


if __name__ == "__main__":
    home = Path(os.environ["KESTREL2_DATA"])
    at = datetime.now(UTC)
    sys.exit(main(home / bars.LIVE, sys.argv[1:], store_repair.broker(home, at)))
