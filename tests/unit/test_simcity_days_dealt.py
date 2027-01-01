"""simcity: what is done to a desk on a day of a world is dealt by the world and the day alone, so
one morning lost by the desk moves nothing on the mornings after it."""

from __future__ import annotations

import random
from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from desk import simcity

BEGAN = date(2026, 1, 1)
DAYS = [BEGAN + timedelta(days=n) for n in range(1, 301)]


class _Reckoned(Exception):
    """The world's days are all lived; its reckoning is not this test's."""


def _lived(monkeypatch: pytest.MonkeyPatch, unfit: set[date]) -> dict[date, float]:
    """The number each scenario drew on its day, in one world whose desk had no stop resting on
    the unfit mornings, so nothing could be done to it then."""
    drew: dict[date, float] = {}
    today = [BEGAN]

    def happen(life: Any, on: date) -> None:
        drew[on] = life.rng.random()

    def now(part: str) -> None:
        if part == simcity.RECKONING:
            raise _Reckoned

    def morning(_life: Any, on: date) -> None:
        today[0] = on

    monkeypatch.setattr(simcity, "morning", morning)
    monkeypatch.setattr(simcity, "MORNINGS", ())
    monkeypatch.setattr(simcity, "EVENTS", tuple((f"scenario {n}", happen) for n in range(20)))
    monkeypatch.setattr(simcity, "_break", lambda *_: False)
    life = SimpleNamespace(
        seed=41,
        rng=random.Random(41),  # noqa: S311 - a repeatable draw, not a secret
        began=BEGAN,
        planted="",
        market={"line": [SimpleNamespace(day=day) for day in DAYS]},
        records=[SimpleNamespace(mismatches=())],
        done={simcity.STOPS},
        census=SimpleNamespace(now=now),
        pretend=SimpleNamespace(quiet=False, stops=lambda: today[0] not in unfit),
        settle=lambda *_: None,
        live=lambda _on: None,
    )
    with pytest.raises(_Reckoned):
        simcity._live(life)  # type: ignore[arg-type]
    return drew


def test_one_lost_morning_moves_nothing_done_on_the_mornings_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    judged = set(DAYS[:200])  #: the last days are forced, to live the scenarios still owed
    whole = _lived(monkeypatch, set())
    lost = sorted(whole)[5]
    kept = {day: drew for day, drew in whole.items() if day in judged and day != lost}
    assert len(kept) > 10
    after = _lived(monkeypatch, {lost})
    assert {day: drew for day, drew in after.items() if day in judged} == kept
    assert simcity.DEALT != "seed, day, line's order count (#6822)", "a new way, a new name"
