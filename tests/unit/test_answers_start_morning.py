"""Each trading morning's pre-flight has a run of the known answers it can call ready."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from desk import answers_start, command, venues
from desk.lines import Line
from desk.store import Bar
from lab import judge_board, judge_fresh, known_answers, ladder

TOOK = timedelta(minutes=14)  #: a run's length: 13.5 minutes measured on 21 Dec
REFRESHED = time(5, 0)  #: the night's price refresh has ended: yesterday's closes are held
ROUNDS = (time(5, 30), time(22, 0))  #: the desk's rounds, every five minutes, weekdays alone
ASKED = time(7, 15)  #: the pre-flight
WEEK = [date(2027, 1, day) for day in (7, 8, 11, 12)]  #: Thursday, Friday, Monday, Tuesday


def _closes(line: Line, now: datetime) -> Sequence[Bar]:
    """What the store holds at `now`: every close the last night's refresh could bring."""
    nights = 1 if now.time() >= REFRESHED else 2
    days = venues.sessions(line.venue, ladder.END - timedelta(7), now.date() - timedelta(nights))
    flat = Decimal(100)
    return [Bar(day, flat, flat, flat, flat, 1000) for day in days]


def test_every_mornings_preflight_finds_a_run_of_the_last_day_on_the_last_sessions_prices(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root, clock = tmp_path / "desk", [datetime.now(UTC)]

    def popen(args: Any, *_: Any, **__: Any) -> Any:
        assert "lab.known_answers" in args
        ended = clock[0] + TOOK
        why = judge_fresh.faults(lambda line: _closes(line, ended), ended, judge_board.funds())
        old = [f"{known_answers.NOT_FRESH}: {said}" for said in why[:1]]
        known_answers.keep(tmp_path, "the ladder", old, ended)
        return Mock()

    monkeypatch.setattr(subprocess, "Popen", popen)
    said: dict[str, str] = {}
    for day in WEEK:
        at = datetime.combine(day, ROUNDS[0], UTC)  # winter: the UK's clock is UTC
        while at.time() <= ROUNDS[1]:
            if at.time() == ASKED and day != WEEK[0]:
                try:
                    said[f"{day:%a}"] = command._rungs(root, at)
                except command.Stale as why:
                    said[f"{day:%a}"] = f"NOT READY: {why}"
            clock[0] = at
            answers_start.start(root, at)
            at += timedelta(minutes=5)
    assert list(said) == ["Fri", "Mon", "Tue"]
    assert not [f"{day} {words}" for day, words in said.items() if "NOT READY" in words]
