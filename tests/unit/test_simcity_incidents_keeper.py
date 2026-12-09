"""simcity_incidents: the store's locks lived as scenarios. The keeper's job of 1 December,
OperationalError 'database is locked': green when a round beside a held long database ends, red
when it rolls. desk-day's step of 8 December, StoreWait on market_live.db: green when its read of
the live price beside a held write reads at once, red on that evening's opener."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from test_simcity import NOW, RATES, ROOM, SHORT

from desk import bars, keeper_live, simcity, simcity_incidents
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
    """A round never rolls (O349); with the roll put back, the held lock ends the night."""
    event = ((simcity_incidents.ROUND_LOCK, simcity_incidents.round_beside_lock),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)
    result = simcity.run(tmp_path / "kept", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.ROUND_LOCK not in str(result.broken)
    assert simcity_incidents.ROUND_LOCK in result.census["day.run"]
    monkeypatch.setattr(keeper_live, "rounds", rolled)
    with pytest.raises(sqlite3.OperationalError, match="locked"):  #: job:keeper, 1 December
        simcity.run(tmp_path / "rolled", SHORT, ROOM, RATES, NOW, (1, 2, 3))


def test_desk_days_live_read_beside_a_held_store_reads_and_on_the_eighth_of_decembers_code_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """8 December 13:59, job:desk-day StoreWait: a reader then took the write lock to mark the
    store's days (24711a0f); since #4050 it never does, so the step's read is served at once."""
    event = ((simcity_incidents.LIVE_READ, simcity_incidents.live_read_beside_lock),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)
    result = simcity.run(tmp_path / "read", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.LIVE_READ not in str(result.broken)
    assert simcity_incidents.LIVE_READ in result.census["day.run"]
    opened = bars.opened  #: 8 December's opener: every reader a writer, marks and all
    monkeypatch.setattr(bars, "opened", lambda file, **_: opened(file))
    with pytest.raises(bars.StoreWait, match="locked"):  #: job:desk-day, 8 December
        simcity.run(tmp_path / "eighth", SHORT, ROOM, RATES, NOW, (1, 2, 3))
