"""RB-1114: the search goes in waves, a whole neighbourhood of settings a line, one family first."""

import math
import random
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from lab import (
    cell,
    grid_search,
    history_bars,
    plateau,
    search_waves,
    universe,
)

EMA = "price_vs_ema_vs_time"
LINES = universe.UNIVERSE[:3]


def _bars(prices: Sequence[float], first: date = date(2010, 1, 1)) -> list[Bar]:
    """A bar a day: opened at the last close, closed at the price given, in whole pence."""
    out, before = [], Decimal(str(round(prices[0], 2)))
    for n, price in enumerate(prices):
        close = Decimal(str(round(price, 2)))
        high, low = max(before, close), min(before, close)
        out.append(Bar(first + timedelta(n), before, high, low, close, 1000))
        before = close
    return out


def _swings(count: int = 4200) -> list[Bar]:
    """Long even swings of forty days: any short average catches each, so all of them earn. Each
    swing is a little unlike the last, or its trades would have no spread to be judged by."""
    prices, price = [], 100.0
    for n in range(count):
        size = 0.02 + 0.004 * ((n // 40) % 5)
        price *= math.exp(size if n // 20 % 2 == 0 else -size)
        prices.append(price)
    return _bars(prices)


def _noise(seed: int, count: int = 3000) -> list[Bar]:
    """Prices with nothing in them: what earns on them is luck."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test walk, not a secret
    prices, price = [], 100.0
    for _ in range(count):
        price *= math.exp(rng.gauss(0.0, 0.03))
        prices.append(price)
    return _bars(prices)


def _walk(home: Path, bars_of: search_waves.Reader, most: int = 10**9) -> str:
    return search_waves.walk(LINES, {"daily": bars_of}, home, most)


def _wave(home: Path) -> search_waves.Wave:
    return search_waves.Wave(home / "waves" / "waves.db", EMA, "daily")


@pytest.fixture
def small(monkeypatch: pytest.MonkeyPatch) -> None:
    """One family, a few neighbouring averages, so an invented wave is quick."""
    monkeypatch.setattr(search_waves, "GRIDS", {EMA: ((5, 6, 7, 8, 9, 10, 11),)})


@pytest.mark.usefixtures("small")
def test_a_planted_plateau_is_found_on_its_ticker_and_over_every_line(tmp_path: Path) -> None:
    """Swings that every neighbouring average catches: the wave names the plateau's centre for each
    line and for all of them together, beside holding, in three lines, every try told."""
    first, second, third = _walk(tmp_path, lambda _: _swings()).splitlines()
    assert first == f"{EMA}, whole: 7 settings by 3 stops; of 3 lines 3 on daily bars; 84 tries"
    assert second.startswith("One setting for every line: daily pooled universe: (")
    assert "holding" in second
    assert "earned again and beat holding: 3 " in third
    found = _wave(tmp_path).found()
    names = {name for name, _ in found}
    assert names == {f"daily {ln.venue}-{ln.symbol}:" for ln in LINES} | {"daily pooled universe:"}
    assert {c.kind for _, c in found} == {"find"}
    assert all(c.beat and 5 < c.setting[0] < 11 for _, c in found), "never the grid's own edge"
    page = (tmp_path / "waves" / f"{EMA}.txt").read_text("utf-8")
    assert all(name in page for name in names)


@pytest.mark.usefixtures("small")
def test_a_lone_lucky_setting_is_no_plateau(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On noise one setting is handed the days that rose, as luck would, on both stretches of
    years; its neighbours trade as they do. It passes the first rung and nothing is found."""
    bars, real = _noise(1), cell.family
    rose = [(n, n + 5) for n in range(0, len(bars) - 8, 8) if bars[n + 6].open > bars[n + 1].open]

    def lucky(name: str, seen: Sequence[Bar], some: Sequence[tuple[int, ...]]) -> list[Any]:
        told = zip(some, real(name, seen, some), strict=True)
        return [dict.fromkeys(answer, rose) if s == (8,) else answer for s, answer in told]

    monkeypatch.setattr(cell, "family", lucky)
    said = _walk(tmp_path, lambda _: bars).splitlines()
    assert said[1] == "One setting for every line: no plateau"
    assert said[2].startswith("Ticker by ticker: 0 plateaus")
    book = _wave(tmp_path).book
    assert book is not None
    marks = search_waves.surface(EMA, LINES[0], book.gains[:, ::3], book.trades[0, ::3])
    assert [s for s, verdict in marks.items() if verdict.passed] == [(8,)], "the lucky one passed"


@pytest.mark.usefixtures("small")
def test_a_wave_cut_short_carries_on_and_ends_with_an_unbroken_ones_answer(tmp_path: Path) -> None:
    """A call given one line's settings keeps that line; the next begins with the second, reads
    none twice, and the page is the page of a wave never stopped."""
    asked: list[str] = []

    def bars_of(line: Line) -> list[Bar]:
        asked.append(line.symbol)
        return _swings(1200)

    for home in ("cut", "whole"):
        (tmp_path / home).mkdir()
    assert "NOT YET WHOLE" in _walk(tmp_path / "cut", bars_of, 7)
    assert len(asked) == 1
    for home in ("cut", "whole"):
        assert f"{EMA}, whole" in _walk(tmp_path / home, bars_of)
        assert _walk(tmp_path / home, bars_of) == "every wave is whole"
    assert len(asked) == 6, "three lines a wave, none read twice"
    pages = [(tmp_path / h / "waves" / f"{EMA}.txt").read_text("utf-8") for h in ("cut", "whole")]
    assert pages[0] == pages[1]


def test_one_family_is_whole_before_the_next_begins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(search_waves, "GRIDS", {EMA: ((5, 6, 7),), "obv": ((5, 6, 7),)})
    said = _walk(tmp_path, lambda _: _swings(600), 6)
    assert EMA in said
    assert "obv" not in said
    assert "obv, whole" in _walk(tmp_path, lambda _: _swings(600))


def test_no_bar_of_the_sealed_year_reaches_a_wave() -> None:
    """An hour after the seal is left out, a week the seal falls inside is never built, and a day
    past it is refused loudly by the look itself."""
    seal, line, price = history_bars.SEALED_TO, LINES[0], Decimal(100)
    hours = [
        Timed("1h", datetime.combine(day, time(15), UTC), price, price, price, price, 10)
        for day in (seal, seal + timedelta(1))
    ]
    assert search_waves.sealed(lambda _: hours, line) == hours[:1]
    recent = (seal - timedelta(n) for n in range(30, -1, -1))
    days = [Bar(day, price, price, price, price, 10) for day in recent if day.weekday() < 5]
    built = search_waves.weeks(lambda _: days, line)
    assert built
    assert all(week.start.date() + timedelta(4) <= seal for week in built)
    late = _bars([100.0 + n % 7 for n in range(400)], seal - timedelta(398))
    with pytest.raises(ValueError, match="sealed last year"):
        search_waves.look(EMA, late)


@pytest.mark.parametrize("family", search_waves.GRIDS)
def test_every_familys_neighbourhood_can_show_a_plateau_inside_his_ranges(family: str) -> None:
    """Were every setting to pass, one would stand on a plateau, z-score, RSI mean reversion and EMA
    pullback too; and no value leaves the family's own range."""
    grid, settings = search_waves.GRIDS[family], search_waves.settings(family)
    rising = np.tile(np.array([[0.01], [0.02], [0.01], [0.03]]), (30, len(settings)))
    marks = search_waves.surface(family, LINES[0], rising, np.full(len(settings), 99))
    assert plateau.choose(grid, marks).passed
    his = list(zip(*grid_search.WHOLE_RANGES[family], strict=True))
    for values in grid:  #: two averages of one grid, a fast and a slow, share one range
        alike = [n for each in range(len(grid)) if grid[each] == values for n in his[each]]
        assert min(alike) <= values[0]
        assert values[-1] <= max(alike)


def test_the_first_wave_is_price_against_the_ema_and_every_family_has_one() -> None:
    assert next(iter(search_waves.GRIDS)) == EMA
    assert set(search_waves.GRIDS) == set(grid_search.WHOLE_RANGES)
    assert (5, 6) in search_waves.settings("ema_cross")
    assert (6, 5) not in search_waves.settings("ema_cross")
