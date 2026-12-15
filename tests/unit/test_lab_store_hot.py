"""The store's hot check: a short cell is named by span and line and fails; a whole store passes;
a line no source prices is listed apart, never counted."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import audit, bars
from desk.spans import Timed
from desk.store import Bar
from lab import store_hot

NOW = datetime.combine(date(2026, 11, 17), time(), UTC)
ONE = Decimal(600)


def test_a_held_cell_short_of_the_last_ended_session_is_named_by_span_and_ends_one(
    tmp_path: Path,
) -> None:
    path, spy = tmp_path / bars.LIVE, audit.line_of("US", "SPY")
    with bars.writing(path, bars.Source.IBKR) as held:
        held.days(spy, [Bar(date(2026, 11, d), ONE, ONE + 1, ONE - 1, ONE, 1000) for d in (13, 16)])
    assert store_hot.report(path, NOW) == ("store hot: 0 of 1 held cells short", True)

    with bars.writing(path, bars.Source.IBKR) as held:  # a studied line no source has priced
        held.days(audit.line_of("US", "ZZZZ"), [Bar(date(2026, 9, 1), ONE, ONE, ONE, ONE, 1)])
    said, hot = store_hot.report(path, NOW)
    assert hot and said.endswith(
        "0 of 2 held cells short; apart: ZZZZ, no source priced it since 2026-09-01"
    )

    old = datetime(2026, 11, 10, 15, tzinfo=UTC)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(audit.line_of("LSE", "ISF"), "1h", [Timed("1h", old, ONE, ONE, ONE, ONE, 5)])
    said, hot = store_hot.report(path, NOW)
    assert not hot and "1 of 3 held cells short (1h 1); first: ISF/1h (newest 2026-11-10" in said


def test_a_held_row_with_no_bar_is_told_empty_and_never_counted_short(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    with bars.writing(path, bars.Source.IBKR) as held:
        held.days(audit.line_of("US", "SPY"), [Bar(date(2026, 11, 16), ONE, ONE, ONE, ONE, 1)])
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("INSERT INTO held VALUES ('US', 'SPY', '2m')")
    said, hot = store_hot.report(path, NOW)
    assert hot and said == "store hot: 0 of 2 held cells short; 1 empty"

    old = datetime(2026, 11, 10, 15, tzinfo=UTC)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(audit.line_of("US", "SPY"), "1h", [Timed("1h", old, ONE, ONE, ONE, ONE, 5)])
    said, hot = store_hot.report(path, NOW)
    assert not hot and "1 of 3 held cells short (1h 1); first: SPY/1h" in said and "1 empty" in said
