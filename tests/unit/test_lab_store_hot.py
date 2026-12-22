"""The store's hot check: a short cell is named by span and line and fails; a whole store passes;
a line no source prices is listed apart, never counted."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import audit, bars, venues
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


def test_a_short_cell_is_named_with_the_fills_last_ask_of_it_or_that_none_was_made_and_the_check_still_fails(  # noqa: E501 - the card names this test
    tmp_path: Path,
) -> None:
    path, old = tmp_path / bars.LIVE, datetime(2026, 11, 10, 15, tzinfo=UTC)
    with bars.writing(path, bars.Source.IBKR) as held:
        for venue, symbol in (("LSE", "ISF"), ("US", "QQQ"), ("US", "SPY")):
            held.timed(
                audit.line_of(venue, symbol), "1h", [Timed("1h", old, ONE, ONE, ONE, ONE, 5)]
            )
    row = {"on": "2026-11-17"}
    notes = {
        "refused": {"LSE/ISF/1h": {**row, "why": "pacing violation"}},
        "quiet": {"US/QQQ/1h": {**row, "why": "none given"}},
    }
    (tmp_path / store_hot.FILL_NOTES).write_text(json.dumps(notes), "utf-8")
    said, hot = store_hot.report(path, NOW)
    assert not hot and "3 of 3 held cells short (1h 3)" in said
    assert "ISF/1h (" in said and "fill: asked and refused on 2026-11-17: pacing violation" in said
    assert "fill: asked and answered no bar on 2026-11-17: none given" in said
    assert "fill: not asked since 2026-11-16" in said


def test_a_span_fresh_at_its_end_but_begun_weeks_after_its_source_is_told_too_shallow(
    tmp_path: Path,
) -> None:
    now, one = datetime.combine(date(2026, 11, 17), time(), UTC), Decimal(600)
    path, newest = tmp_path / bars.LIVE, datetime(2026, 11, 16, 20, 58, tzinfo=UTC)
    # sixty days back is Friday 18 September: SPY's first bar is as deep as its source goes
    begun = {"SPY": date(2026, 9, 18), "QQQ": date(2026, 11, 9)}
    days = (date(2026, 9, 1), date(2026, 9, 18), date(2026, 11, 9), date(2026, 11, 16))
    with bars.writing(path, bars.Source.IBKR) as held:
        for symbol, first in begun.items():
            line = audit.line_of("US", symbol)
            held.days(line, [Bar(day, one, one + 1, one - 1, one, 1000) for day in days])
            ends = (
                datetime.combine(first, time(15), UTC),
                datetime.combine(date(2026, 11, 9), time(15), UTC),
                newest,
            )
            held.timed(line, "2m", [Timed("2m", at, one, one, one, one, 5) for at in ends])

    said, _ = store_hot.report(path, now)

    assert "0 of 4 held cells short" in said  # every newest bar is there; only the depth is not
    assert "1 of 2 short spans too shallow (2m 1)" in said
    assert "QQQ/2m (from 2026-11-09, its source holds 2026-09-18)" in said
    assert "SPY/2m" not in said


def test_a_span_with_a_week_missing_in_its_middle_is_counted_and_named_by_its_first_missing_session(
    tmp_path: Path,
) -> None:
    now, one = datetime.combine(date(2026, 11, 17), time(), UTC), Decimal(600)
    path = tmp_path / bars.LIVE
    days = list(venues.sessions("US", date(2026, 9, 18), date(2026, 11, 16)))
    gone = {date(2026, 10, d) for d in (12, 13, 14, 15, 16)}
    with bars.writing(path, bars.Source.IBKR) as held:
        for symbol in ("SPY", "QQQ", "GLD"):
            line = audit.line_of("US", symbol)
            traded = [d for d in days if symbol != "GLD" or d not in gone]  # GLD did not trade
            held.days(line, [Bar(d, one, one + 1, one - 1, one, 1000) for d in traded])
            short = [d for d in days if symbol == "SPY" or d not in gone]
            ends = [datetime.combine(d, time(15), UTC) for d in short]
            ends.append(datetime(2026, 11, 16, 20, 58, tzinfo=UTC))
            held.timed(line, "2m", [Timed("2m", at, one, one, one, one, 5) for at in ends])

    said, _ = store_hot.report(path, now)

    assert "0 of 6 held cells short" in said  # both ends are there; only the middle is not
    assert "1 of 3 short spans with sessions missing mid-history (2m 1)" in said
    assert "QQQ/2m (5 missing, first 2026-10-12)" in said
    assert "SPY/2m" not in said
    assert "GLD/2m" not in said  # a day the line did not trade is no hole
