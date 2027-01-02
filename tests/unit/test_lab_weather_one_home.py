"""RB-1118: the ladder names the four kinds of weather by the desk's own rule, kept once."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from desk import weather as desk_weather
from desk.store import Bar
from lab import weather


def _bars() -> list[Bar]:
    moves = np.random.default_rng(3).normal(0.0005, 0.01, 420)
    closes = [Decimal(str(round(float(c), 2))) for c in 100 * np.exp(np.cumsum(moves))]
    first = date(2024, 1, 1)
    return [Bar(first + timedelta(n), c, c, c, c, 1) for n, c in enumerate(closes)]


def test_the_ladder_names_the_four_kinds_by_the_desks_own_rule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bars = _bars()
    asked = range(260, len(bars), 4)

    def desks() -> list[str]:
        return [str(desk_weather.kind_at(bars[:n], bars[n].day, bars[n].close)) for n in asked]

    def ladders() -> list[str]:
        named = weather.four_kinds(bars)
        return [str(named[bars[n].day]) for n in asked]

    before = desks()
    assert ladders() == before and "warming" in before and len(set(before)) > 2
    monkeypatch.setattr(desk_weather, "KIND_NET_SHARE", Decimal(2))  #: no path ever nets so much
    after = desks()
    assert after != before and ladders() == after, "the ladder keeps a rule of its own"
    handed: list[int] = []
    rule = desk_weather.kind_at

    def spy(seen: Sequence[Bar], day: date, price: Decimal) -> desk_weather.Kind:
        handed.append(len(seen))
        return rule(seen, day, price)

    monkeypatch.setattr(desk_weather, "kind_at", spy)
    weather.four_kinds(bars)
    ready = desk_weather.VOL_DAYS + desk_weather.KIND_RANK_DAYS
    assert max(handed) == ready, "a day was handed more history than its name needs"
