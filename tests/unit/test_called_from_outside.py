"""What the jobs outside this repository call in the desk and the lab keeps its shape.

The program that runs the jobs calls these functions, so a changed argument here ends its job
live, never a test (13 Dec: the greenkeeper died on every pass 07:54 to 08:22, #5211). Change
one and its caller together.
"""

from __future__ import annotations

import inspect
import re
from collections.abc import Callable
from dataclasses import fields
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from desk import (
    backfill,
    bars,
    conformance_tape,
    day,
    history,
    history_write,
    listing,
    paper,
    quality,
    store,
    streak,
    venues,
)
from desk.lines import LINES
from desk.quality_kinds import Finding, Kind
from lab import feasibility, headstart_days, history_bars, intraday

#: each function called from outside: how many values it is handed in order, then by name
CALLED: tuple[tuple[Callable[..., object], int, tuple[str, ...]], ...] = (
    (backfill.fill, 4, ()),
    (backfill.ordered, 3, ()),
    (bars.daily, 2, ()),
    (bars.files, 1, ()),
    (conformance_tape.round_at, 2, ()),
    (day.records, 1, ()),
    (history.firsts, 3, ()),
    (history.quiet, 1, ()),
    (history.request, 4, ()),
    (history_write.keeper, 2, ()),
    (history_write.recent, 1, ()),
    (history_write.roll, 3, ("since",)),
    (listing.kept, 4, ()),
    (paper.Door, 1, ()),
    (paper.Slow, 2, ()),
    (paper.dial, 1, ("seconds",)),
    (paper.message, 3, ()),
    (paper.other, 1, ()),
    (paper.receive, 1, ()),
    (paper.start, 3, ()),
    (quality._last_session, 2, ()),
    (quality._missing, 3, ()),
    (quality.databases, 1, ()),
    (quality.judged, 3, ()),
    (store.Refused, 1, ()),
    (streak.count, 1, ()),
    (venues.sessions, 3, ()),
    (headstart_days.local, 2, ()),
    (history_bars.database, 1, ()),
    (history_bars.holes, 1, ()),
    (intraday.lines, 2, ()),
)


@pytest.mark.parametrize(
    ("called", "handed", "named"), CALLED, ids=lambda v: getattr(v, "__qualname__", None)
)
def test_each_function_called_from_outside_still_takes_what_it_is_handed(
    called: Callable[..., object], handed: int, named: tuple[str, ...]
) -> None:
    inspect.signature(called).bind(*range(handed), **dict.fromkeys(named))


def test_what_the_outside_reads_from_an_answer_keeps_its_name_and_its_words() -> None:
    assert {"db", "line", "span", "why"} <= set(quality.Judged._fields)
    assert {"gap", "stale", "outage hole", "other hole"} <= {kind.value for kind in Kind}
    assert Finding("holds no bar", Kind.GAP).first is None
    assert "days" in {field.name for field in fields(streak.Streak)}
    said = feasibility._say("EPON", ["one", "two"], frozenset({"one"}), ["one", "two"])
    assert (count := re.search(r"(\d+) of (\d+) asked", said)) and count.groups() == ("1", "3")


def test_every_finding_of_a_cell_carries_the_day_to_ask_from_never_only_in_its_words(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The greenkeeper read that day from the words; "3 days moved off IBKR" has none to read."""
    now, spy = (
        datetime(2026, 11, 17, 12, tzinfo=UTC),
        next(ln for ln in LINES if ln.symbol == "SPY"),
    )
    due, gone = quality._last_session(spy, now), date(2026, 11, 12)
    old = due - timedelta(7)
    newest: dict[str, tuple[int, ...] | None] = {"at": None}
    monkeypatch.setattr(bars, "newest", lambda *_: newest["at"])
    monkeypatch.setattr(bars, "moved_off", lambda *_: [gone])
    monkeypatch.setattr(quality, "_outage", lambda *_: [1, 2])
    monkeypatch.setattr(quality, "_missing", lambda *_: [gone])
    monkeypatch.setattr(backfill, "_held", lambda *_: ())

    def found(span: str, at: date | None) -> tuple[Kind, date | None]:
        seconds = int(datetime(at.year, at.month, at.day, 12, tzinfo=UTC).timestamp()) if at else 0
        newest["at"] = None if at is None else (at.toordinal() if span == "daily" else seconds,)
        said = quality.cell(Path("none"), spy, span, now)
        assert said is not None
        return said.kind, said.first

    assert found("daily", None) == (Kind.GAP, None)
    assert found("daily", old) == (Kind.STALE, old)
    assert found("5m", due) == (Kind.OUTAGE, due)
    assert found("daily", due) == (Kind.FAULT, gone)
    monkeypatch.setattr(bars, "moved_off", lambda *_: [])
    assert found("daily", due) == (Kind.HOLE, gone)
