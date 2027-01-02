"""One kind of weather a day out of four, on planted stretches of each, blind to the future."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import weather as desk_weather
from desk.store import Bar
from lab import ladder, ladder_set_epon, market, weather
from lab.batch import Bars

START = date(2020, 1, 1)
#: each planted stretch: its sessions, its daily drift, and its swing (None: small, ever smaller)
RISING = (320, Decimal("0.003"), None)
BACK_AND_FORTH = (60, Decimal(0), None)
FALLING = (160, Decimal("-0.003"), None)
WILD = (30, Decimal(0), Decimal("0.04"))


def _planted(*stretches: tuple[int, Decimal, Decimal | None]) -> list[Bar]:
    """A close a day: the stretch's drift, and a swing that goes up one day and down the next."""
    closes = [Decimal(100)]
    for sessions, drift, swing in stretches:
        for _ in range(sessions):
            n = len(closes)
            size = swing if swing is not None else Decimal("0.002") - n * Decimal("0.000003")
            closes.append(closes[-1] * (1 + drift + (size if n % 2 else -size)))
    return [Bar(START + timedelta(days=n), c, c, c, c, 1) for n, c in enumerate(closes)]


def test_each_day_has_one_of_four_kinds_from_closes_up_to_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bars = _planted(RISING, BACK_AND_FORTH, FALLING, WILD)
    labels = weather.four_kinds(bars)
    said = list(labels.values())
    assert list(labels) == [bar.day for bar in bars]
    # the end of each stretch, where nothing of the one before is left in the short layers
    assert set(said[300:321]) == {"up"}
    assert set(said[365:381]) == {"choppy"}
    assert set(said[520:541]) == {"down"}
    assert set(said[555:]) == {"high swing"}
    # the wild days go nowhere as well: high swing is said before choppy, and before the trend
    with monkeypatch.context() as calm:
        calm.setattr(desk_weather, "volatility", lambda _: Decimal(0))
        assert set(list(weather.four_kinds(bars).values())[565:]) == {"choppy"}
    # the slowest layer, the swing's, needs 20 returns and 252 readings before it speaks
    ready = weather.VOL_WINDOW + weather.VOL_RANK
    assert set(said[:ready]) == {"warming"} and "warming" not in said[ready:]
    for last in (ready, 330, 375, 545, 560):
        cut = weather.four_kinds(bars[: last + 1])
        assert list(cut.values()) == said[: last + 1]
    # the trend, which decides who trades, says what it said
    assert set(weather.trend(bars).values()) == {"up", "down", "warming"}
    with pytest.raises(ValueError, match="oldest first"):
        weather.four_kinds(bars[::-1])


def _door(bars: list[Bar]) -> Bars:
    return lambda _: bars


def test_the_ladders_weather_line_says_the_markets_kind_on_its_last_day(tmp_path: Path) -> None:
    us = market.line_for(ladder.MARKETS["US"])
    for bars, kind in (
        (_planted(RISING, BACK_AND_FORTH), "choppy on 2021-01-15"),
        (_planted(WILD), "warming on 2020-01-31"),
        ([], "not known, no bars"),
    ):
        said = ladder_set_epon.weather_line(tmp_path, _door(bars), [us], {})
        assert f"; the US market's kind: {kind}; " in said
