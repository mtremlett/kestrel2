"""A hole every source answered empty: named once, never red, asked again once kept long."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
import test_quality as tq

from desk import backfill, bars, quality
from desk.bars import Five
from desk.store import Bar, Refused


def test_a_hole_every_source_answered_empty_is_named_never_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A settled session every source in rank answered empty is kept with the sources and the day
    asked, named once, never red and not asked again until its keep ends (O231 (4)); a hole a
    source refused, one not yet settled, or one asked before a source was added, stays red."""
    asked: list[date] = []

    def empty(_line: object, day: date) -> list[Bar]:
        asked.append(day)
        return []

    path = tq.seeded(tmp_path / "a", {tq.DAYS[1], tq.DAYS[3], tq.DAYS[5]})
    at, price = datetime.combine(tq.DAYS[0], time(15), UTC), Decimal(609)
    with bars.writing(path, bars.Source.IBKR) as held:  # five-minute bars held, none on a hole
        held.five(tq.SPY, [Five(at, price, price, price, price, 10)])
    said = quality.monitor(path, [tq.SPY], empty, empty, tq.NOW)
    words = "asked 2026-11-17 of IBKR paper / archive, backfilled / rollup:5m"
    assert "RED" in said and "SPY: 1 sessions missing, the first 2026-11-16" in said
    assert said.endswith(
        f"; answered empty: SPY 2 sessions, the first 2026-11-10, {words} at {tq.STAMP}"
    )
    first = len(asked)
    again = quality.monitor(path, [tq.SPY], empty, empty, tq.NOW)
    assert again.startswith(said.split("unfilled")[0] + "unfilled 1: SPY 2026-11-16")
    assert asked[first:] == [tq.DAYS[5], tq.DAYS[5]]  # the settled holes were never asked again
    assert len(backfill.answered(path, (), tq.TODAY + backfill.EMPTY_KEPT - timedelta(1))) == 2
    assert (
        backfill.answered(path, (), tq.TODAY + backfill.EMPTY_KEPT) == {}
    )  # asked again once kept long
    half = tq.seeded(tmp_path / "b", {tq.DAYS[1], tq.DAYS[3]})
    said = quality.monitor(
        half, [tq.SPY], lambda one, d: [] if d == tq.DAYS[1] else tq.refuse(one, d), empty, tq.NOW
    )
    assert "SPY: 1 sessions missing, the first 2026-11-12" in said
    assert "answered empty: SPY 1 sessions, the first 2026-11-10" in said
    monkeypatch.setattr(bars, "rolled_day", lambda *_: Refused("a partial session"))
    said = quality.monitor(
        path := tq.seeded(tmp_path / "c", {tq.DAYS[1]}), [tq.SPY], empty, empty, tq.NOW
    )
    assert "SPY: 1 sessions missing" in said and backfill.answered(path, (), tq.TODAY) == {}
