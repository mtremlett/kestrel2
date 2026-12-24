"""A SimCity night that dies keeps what it had already found broken, so the pre-flight halts on it
and never takes it for a night that found nothing (blind review of RB-735)."""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Lock
from types import SimpleNamespace
from typing import Any, NoReturn

import pytest
from test_simcitycmd import NOW, RATES, SHORT
from test_simcitycmd import saved as saved

from desk import command, day, simcity, simcitycmd
from desk.broker import Pretend
from desk.orders import Settings

KEPT = ("Stress: all kept.", simcitycmd.Lifecycle(1, 0, 0, 0))
PROMISE = "a planted promise"
SATURDAY = NOW.replace(day=15)


def _dies(*_: object, **__: object) -> NoReturn:
    raise PermissionError("planted fault")


@pytest.fixture
def lived(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., Exception]:
    """A deep night that dies: what the pre-flight's reader makes of the line it kept."""
    monkeypatch.setattr(simcity, "WORLDS", range(3))
    whole = simcity.run

    def night(broken: tuple[str, ...] | None = (), now: Any = NOW) -> Exception:
        if broken is not None:  #: a quick night of one world, its breaks planted

            def one(*a: Any) -> simcity.Night:
                made = whole(a[0], a[1], a[2], a[3], a[4], range(1))
                return replace(made, census={}, broken=broken or (), alarms=())

            monkeypatch.setattr(simcity, "run", one)
        with pytest.raises(PermissionError, match="planted"):
            simcitycmd.main(["--full"], {"KESTREL2_DATA": str(tmp_path)}, lambda: now)
        with pytest.raises(ValueError, match="SIMCITY DIED") as read:
            command._record(tmp_path / command.ROOT, simcitycmd.DEEP_RECORD)
        return read.value

    return night


@pytest.mark.parametrize("step", ["stress", "round_trip", "breaks_told"])
def test_a_break_the_worlds_found_outlives_a_later_step_that_dies(
    lived: Callable[..., Exception], monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    monkeypatch.setattr(simcitycmd, "stress", lambda *_: KEPT)
    monkeypatch.setattr(simcitycmd, step, _dies)
    clean = lived((), SATURDAY if step == "breaks_told" else NOW)
    assert isinstance(clean, command.Stale), f"nothing was found: {clean}"
    red = lived((PROMISE,), SATURDAY if step == "breaks_told" else NOW)
    assert not isinstance(red, command.Stale) and PROMISE in str(red), red
    assert "planted fault" in str(red), "what it died of is not named"


@pytest.mark.parametrize(
    ("deep", "cause"),
    [
        (("Stress: BROKEN: a planted day.", KEPT[1]), "a planted day"),
        ((KEPT[0], simcitycmd.Lifecycle(1, 0, 0, 1)), "1 orders stuck working"),
    ],
)
def test_what_the_stress_replay_found_outlives_a_later_step_that_dies(
    lived: Callable[..., Exception], monkeypatch: pytest.MonkeyPatch, deep: Any, cause: str
) -> None:
    monkeypatch.setattr(simcitycmd, "stress", lambda *_: deep)
    monkeypatch.setattr(simcitycmd, "round_trip", _dies)
    red = lived()
    assert not isinstance(red, command.Stale) and cause in str(red), red


@pytest.mark.usefixtures("saved")
def test_a_step_that_dies_part_way_keeps_what_that_step_had_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The replay's broken day, a planted break nothing caught, an order type that ended wrong."""
    days = iter([lambda: SimpleNamespace(mismatches=("VUAG",)), _dies])
    with monkeypatch.context() as patch:
        patch.setattr(day, "run", lambda *_: next(days)())
        patch.setattr(simcitycmd, "WORST", 60)
        found = list[str]()
        with pytest.raises(PermissionError):
            simcitycmd.stress(SHORT, Settings(command.CAPITAL), RATES, found.append)
    assert found and "the book was not the broker's" in found[0], found
    nights = iter([lambda: SimpleNamespace(broken=()), _dies])
    with monkeypatch.context() as patch:
        patch.setattr(simcity, "run", lambda *_, **__: next(nights)())
        found = []
        with pytest.raises(PermissionError):
            simcitycmd.breaks_told(SHORT, None, {}, NOW, found.append)  # type: ignore[arg-type]
    assert len(found) == 1 and simcitycmd.BROKEN_ON_PURPOSE[0] in found[0], found
    monkeypatch.setattr(Pretend, "restop", _dies)
    monkeypatch.setattr(Pretend, "resting_stops", lambda _: {})
    found = []
    with pytest.raises(PermissionError):
        simcitycmd.round_trip(SHORT, found.append)
    assert found == ["round trip: a rested stop ended otherwise"], found


@pytest.mark.parametrize("cores", [1, 3])
def test_a_finished_worlds_break_outlives_another_world_that_dies(
    lived: Callable[..., Exception], monkeypatch: pytest.MonkeyPatch, cores: int
) -> None:
    """Alone or across processes (threads stand in): world 1 breaks a promise, world 2 dies."""
    real, made = simcity.live_world, list[simcity.Account]()

    lock = Lock()  #: one census at a time: threads share what processes do not

    def world(folder: Path, *args: Any) -> simcity.Account:
        seed = args[3]
        if seed == (2 if cores == 1 else 0):  #: across processes the first asked for dies
            time.sleep(0.2)
            _dies()
        with lock:
            made.append(made[0] if made else real(folder, *args))
        account = made[0]
        return replace(account, seed=seed, kept={**account.kept, PROMISE: False})

    monkeypatch.setattr(simcity, "live_world", world)
    monkeypatch.setattr(simcity, "get_context", lambda _: None)
    monkeypatch.setattr(simcity, "ProcessPoolExecutor", lambda n, **_: ThreadPoolExecutor(n))
    monkeypatch.setattr(os, "cpu_count", lambda: cores)
    red = lived(None)
    assert not isinstance(red, command.Stale) and PROMISE in str(red), red
    assert "never happened" not in str(red), "a part of a night is not asked a whole night's"


@pytest.mark.usefixtures("saved")
def test_the_replays_words_never_carry_the_worlds_own_breaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    whole = simcity.run
    monkeypatch.setattr(simcity, "run", lambda *a: replace(whole(*a[:6]), broken=(PROMISE,)))
    monkeypatch.setattr(simcity, "WORLDS", range(1))
    assert simcitycmd.main(["--full"], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW) == 1
    (stress,) = [x for x in capsys.readouterr().out.splitlines() if x.startswith("Stress:")]
    assert PROMISE not in stress, stress
