"""simcity_incidents: the keeper's job of 1 December, OperationalError 'database is locked',
lived as a scenario: green when a round beside a held long database ends, red when it rolls."""

from __future__ import annotations

import contextlib
import re
import sqlite3
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_simcity import NOW, RATES, ROOM, SHORT

from desk import bars, command, keeper_live, simcity, simcity_incidents
from desk.keeper_live import Ask
from desk.lines import Line

ROUNDS = keeper_live.rounds


def rolled(
    hot: Path, lines: Sequence[Line], now: datetime, ask: Ask, back: Ask, settled: timedelta
) -> list[tuple[str, bool]]:
    """The round of 1 December: after its five-minute round it copied the week to the long one."""
    told = ROUNDS(hot, lines, now, ask, back, settled)
    keeper_live.roll(hot, now - keeper_live.RECENT)
    return told


def test_a_keeper_round_beside_a_held_long_database_ends_and_rolling_in_it_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A round never rolls (O349); with the roll put back, the held lock ends the night.
    One world is enough: its census shows the lock was lived, and the rolled night ends in it."""
    event = ((simcity_incidents.ROUND_LOCK, simcity_incidents.round_beside_lock),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "kept", SHORT, ROOM, RATES, NOW, (1,))
    assert simcity_incidents.ROUND_LOCK not in str(result.broken)
    assert simcity_incidents.ROUND_LOCK in result.census["day.run"]
    monkeypatch.setattr(keeper_live, "rounds", rolled)
    with pytest.raises(sqlite3.OperationalError, match="locked"):  #: job:keeper, 1 December
        simcity.run(tmp_path / "rolled", SHORT, ROOM, RATES, NOW, (1,))


def test_a_keeper_round_behind_a_held_live_write_is_refused_by_name_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """14 December, job:keeper-live: the door names the wait; without it the bare lock ends it."""
    event = ((simcity_incidents.LIVE_WAIT, simcity_incidents.keeper_live_wait),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "kept", SHORT, ROOM, RATES, NOW, (1,))
    assert simcity_incidents.LIVE_WAIT not in str(result.broken)
    assert simcity_incidents.LIVE_WAIT in result.census["day.run"]
    monkeypatch.setattr(bars, "named", lambda _file, _seconds: contextlib.nullcontext())
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        simcity.run(tmp_path / "bare", SHORT, ROOM, RATES, NOW, (1,))


def test_a_nightly_roll_behind_a_held_long_write_is_refused_by_name_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """15 December, job:keeper-roll: the door names the wait; without it the bare lock ends it."""
    event = ((simcity_incidents.ROLL_WAIT, simcity_incidents.keeper_roll_wait),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "kept", SHORT, ROOM, RATES, NOW, (1,))
    assert simcity_incidents.ROLL_WAIT not in str(result.broken)
    assert simcity_incidents.ROLL_WAIT in result.census["day.run"]
    monkeypatch.setattr(bars, "named", lambda _file, _seconds: contextlib.nullcontext())
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        simcity.run(tmp_path / "bare", SHORT, ROOM, RATES, NOW, (1,))


def test_a_deep_run_dead_of_a_file_error_is_told_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """14 December, preflight NO-GO on a PermissionError night; with no 'no verdict' it is RED."""
    event = ((simcity_incidents.DIED_NIGHT, simcity_incidents.died_night),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "told", SHORT, ROOM, RATES, NOW, (1,))
    assert simcity_incidents.DIED_NIGHT not in str(result.broken)
    assert simcity_incidents.DIED_NIGHT in result.census["day.run"]
    monkeypatch.setattr(command, "NO_VERDICT", re.compile("never matches"))
    kept: list[bool] = []
    life = SimpleNamespace(desk=tmp_path, promise=lambda _said, ok: kept.append(ok), live=print)
    simcity_incidents.died_night(life, date(2026, 12, 14))  # type: ignore[arg-type]
    assert kept == [False]  #: judged a NO-GO, the promise is broken: the world is RED


def test_a_part_filled_buy_and_a_stranded_buy_are_each_lived_and_put_right_the_morning_after(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """21 December, job:deep: the book not the broker's on PARTIAL and STRAND days. Each fault is
    its own scenario, met on any begun line's order, so no day of two buys is waited for: both
    are lived in one short world and kept; with the morning's repair refused both are red.
    World 2: with the five's stops never raised, world 1 meets only the part-filled buy."""
    events = (
        (simcity_incidents.PART_FILLED, simcity_incidents.part_filled),
        (simcity_incidents.STRANDED, simcity_incidents.stranded),
    )
    monkeypatch.setattr(simcity, "MORNINGS", events)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    kept = simcity.run(tmp_path / "kept", SHORT, ROOM, RATES, NOW, (2,))
    for words, _ in events:
        assert words in kept.census["day.run"]
        assert words not in str(kept.broken)
    monkeypatch.setattr(simcity_incidents, "put_right", lambda *_a: ("nothing put right: x",))
    red = simcity.run(tmp_path / "red", SHORT, ROOM, RATES, NOW, (2,))
    for words, _ in events:
        assert words in str(red.broken)
