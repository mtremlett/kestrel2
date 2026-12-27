"""A SimCity night that dies keeps what it had already found broken, so the pre-flight halts on it
and never takes it for a night that found nothing (blind review of RB-735)."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable, Iterator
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


def _stand_in(monkeypatch: pytest.MonkeyPatch, cores: int) -> None:
    """Threads stand in for the spawned processes, which know nothing of what a test plants."""
    monkeypatch.setattr(simcity, "get_context", lambda _: None)
    monkeypatch.setattr(simcity, "ProcessPoolExecutor", lambda n, **_: ThreadPoolExecutor(n))
    monkeypatch.setattr(os, "cpu_count", lambda: cores)


@pytest.fixture
def lived(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., Exception]:
    """A deep night that dies: what the pre-flight's reader makes of the line it kept."""
    monkeypatch.setattr(simcity, "WORLDS", range(3))
    whole = simcity.run

    def night(
        broken: tuple[str, ...] | None = (), now: Any = NOW, died: Any = PermissionError
    ) -> Exception:
        if broken is not None:  #: a quick night of one world, its breaks planted

            def one(*a: Any) -> simcity.Night:
                made = whole(a[0], a[1], a[2], a[3], a[4], range(1))
                return replace(made, census={}, broken=broken or (), alarms=())

            monkeypatch.setattr(simcity, "run", one)
        with pytest.raises(died, match="planted|no stop"):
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
    days: Iterator[Callable[[], object]] = iter(
        [lambda: SimpleNamespace(mismatches=("VUAG",)), _dies]
    )
    with monkeypatch.context() as patch:
        patch.setattr(day, "run", lambda *_: next(days)())
        patch.setattr(simcitycmd, "WORST", 60)
        found = list[str]()
        with pytest.raises(PermissionError):
            simcitycmd.stress(SHORT, Settings(command.CAPITAL), RATES, found.append)
    assert found and "the book was not the broker's" in found[0], found
    nights: Iterator[Callable[[], object]] = iter([lambda: SimpleNamespace(broken=()), _dies])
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
            return simcity.Account(seed, died="PermissionError: planted fault")
        with lock:
            made.append(made[0] if made else real(folder, *args))
        account = made[0]
        return replace(account, seed=seed, kept={**account.kept, PROMISE: False})

    monkeypatch.setattr(simcity, "live_world", world)
    _stand_in(monkeypatch, cores)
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


class Unprotected(Exception):  # noqa: N818 - named as the desk's own
    """An order fault that no pickle carries back: its making takes two words, its args hold one."""

    def __init__(self, line: str, why: str) -> None:
        super().__init__(f"{line} {why}")


@pytest.mark.parametrize("cores", [1, 3])
@pytest.mark.parametrize("harmful", [True, False])
def test_every_worlds_death_and_what_it_had_broken_by_then_is_kept(
    lived: Callable[..., Exception], monkeypatch: pytest.MonkeyPatch, cores: int, harmful: bool
) -> None:
    """Second blind review: world 0's machine fault hid an order fault in worlds 1 and 2. Every
    world's death is kept; one of no machine fault halts, whichever is raised."""

    def dies(life: Any) -> NoReturn:
        if harmful and life.seed != (0 if cores > 1 else 9):
            raise Unprotected("VUAG", f"has no stop in world {life.seed}")
        _dies()

    _stand_in(monkeypatch, cores)
    monkeypatch.setattr(simcity, "_live", dies)
    read = lived(None, died=(PermissionError, RuntimeError, Unprotected))
    assert isinstance(read, command.Stale) is not harmful, read
    if harmful:
        assert all(f"world {n} died of Unprotected" in str(read) for n in ((1, 2)[: cores - 1]))
        assert "has no stop" in str(read), read


@pytest.mark.parametrize("cores", [1, 3])
def test_a_break_found_in_the_world_that_dies_is_kept(
    lived: Callable[..., Exception], monkeypatch: pytest.MonkeyPatch, cores: int
) -> None:
    def dies(life: Any) -> NoReturn:
        life.promise(PROMISE, False)
        life.owing.add(simcity.THROUGH)  #: still owed as it died: no break, the night was not over
        _dies()

    _stand_in(monkeypatch, cores)
    monkeypatch.setattr(simcity, "_live", dies)
    read = lived(None)
    assert not isinstance(read, command.Stale) and PROMISE in str(read), read
    assert "the gap is owed" not in str(read), read


@pytest.mark.parametrize("broken", [False, True])
def test_a_night_out_of_time_says_no_verdict_and_how_many_worlds_it_finished(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    broken: bool,
) -> None:
    """RB-840: worlds 0 and 1 finish, world 2 outlasts the night's limit of a second."""
    over = threading.Event()

    def world(_folder: Path, *args: Any) -> simcity.Account:
        if args[3] == 2:
            over.wait()  #: until the night is told, however late a full machine gives the limit
        return simcity.Account(args[3], kept={PROMISE: not broken})

    monkeypatch.setattr(simcity, "WORLDS", range(3))
    monkeypatch.setattr(simcity, "live_world", world)
    monkeypatch.setattr(simcitycmd, "PER_WORLD", 1 / 3)
    _stand_in(monkeypatch, 1)
    code = simcitycmd.main(["--full"], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW)
    over.set()
    told = [x for x in capsys.readouterr().out.splitlines() if x.startswith("NO VERDICT")]
    assert code != 0, "a night with no verdict ended green"
    assert len(told) == 1 and "2 of 3 worlds" in told[0], told
    assert "SIMCITY DIED" not in told[0], told
    with pytest.raises(ValueError, match="NO VERDICT") as read:
        command._record(tmp_path / command.ROOT, simcitycmd.DEEP_RECORD)
    assert "2 of 3 worlds" in str(read.value), read.value
    assert isinstance(read.value, command.Stale) is not broken, read.value
    assert (PROMISE in str(read.value)) is broken, read.value
