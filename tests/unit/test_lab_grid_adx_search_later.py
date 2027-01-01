"""The filtered search's best row is chosen on earlier years and told on later ones."""

import re
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pytest

from desk import bars as store
from desk import venues
from desk.bars import Source
from desk.store import Bar
from lab import cell, grid_adx_search, history_bars, universe
from lab.grid_search import LEG

START = date(2020, 1, 6)


class Stop(NamedTuple):
    """A stop as the rows read it: its name."""

    value: str


def _bars(later: int) -> tuple[Bar, ...]:
    """Three hundred days, a saw that climbs; the last hundred climb or fall by `later` a day."""
    closes = [100 + n // 5 + 3 * (n % 7) for n in range(200)]
    closes += [200 + later * n + 3 * (n % 7) for n in range(100)]
    return tuple(
        Bar(START + timedelta(n), Decimal(c), Decimal(c + 1), Decimal(c - 1), Decimal(c), 1000)
        for n, c in enumerate(closes)
    )


def test_the_best_filtered_setting_is_chosen_early_and_told_on_the_later_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The later days never change the choice."""
    monkeypatch.setattr(grid_adx_search, "FILTERS", grid_adx_search.FILTERS[:1])
    monkeypatch.setattr(grid_adx_search, "spaced", lambda whole, _: tuple(whole[:2]))
    chosen, told = [], []
    for later in (1, -1):
        bars = _bars(later)
        monkeypatch.setattr(grid_adx_search, "frame_bars", lambda *_, held=bars: held)
        grid_adx_search.main(["ema_cross", "VUSA"], {"KESTREL2_DATA": str(tmp_path)})
        said = capsys.readouterr().out
        before = f"Best row, chosen on the days before {bars[200].day}: "
        best = [line for line in said.splitlines() if line.startswith(before)]
        assert len(best) == 1, said
        row, after = best[0].split(". From ")
        chosen.append(row)
        told.append(after.split(";")[0])
    assert chosen[0] == chosen[1] and told[0] != told[1]

    bars = _bars(-1)
    two = (*bars[:200], replace(bars[200], day=bars[199].day), *bars[201:])  # a day of two bars
    held = float(two[-1].close / two[199].open) * (1 - LEG) ** 2 - 1
    told = grid_adx_search.later_told("ema_cross", two, ((5, 20),), grid_adx_search.FILTERS)
    assert f"From {two[199].day}" in told and f"holding the line made {held:.1%}" in told

    monkeypatch.setattr(grid_adx_search, "FILTERS", ((7, 100),))
    grid_adx_search.main(["ema_cross", "VUSA"], {"KESTREL2_DATA": str(tmp_path)})
    said = capsys.readouterr().out
    assert f"No row traded on the days before {bars[200].day}: none is named." in said
    assert "Best row" not in said

    bars = _bars(-1)
    gain = float(bars[251].open / bars[191].open) * (1 - LEG) ** 2 - 1
    for sale, outcome in ((250, f"made {gain:.1%}"), (None, "is not yet sold")):

        def across(_family, seen, settings, _adx, sale=sale):  # type: ignore[no-untyped-def]
            held = sale if sale and sale < len(seen) - 1 else None
            return [{Stop("fixed"): [(10, 20), (190, held)]}] * len(settings)

        monkeypatch.setattr(cell, "family", across)
        grid_adx_search.main(["ema_cross", "VUSA"], {"KESTREL2_DATA": str(tmp_path)})
        said = capsys.readouterr().out
        assert f"In neither figure: the trade bought {bars[191].day}, which {outcome}." in said


def test_the_filtered_searchs_best_row_is_chosen_on_earlier_years_and_told_on_later_ones(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two made-up stores alike before the cut and unlike after it choose the same row."""
    line = {each.symbol: each for each in universe.UNIVERSE}["VUSA"]
    end = history_bars.SEALED_TO
    days = venues.sessions(line.venue, end - timedelta(500), end)
    at = len(days) * 2 // 3
    moves = np.random.default_rng(3).normal(0.0, 0.015, len(days))
    monkeypatch.setattr(grid_adx_search, "spaced", lambda *_: ((5, 20), (10, 50)))

    chosen = []
    for name, drift in (("rise", 0.01), ("fall", -0.01)):
        later = np.where(np.arange(len(days)) < at, moves, moves + drift)
        bars = []
        for day, close in zip(days, 50 * np.cumprod(1 + later), strict=True):
            c = Decimal(f"{close:.4f}")
            bars.append(Bar(day, c, c + Decimal("0.2"), c - Decimal("0.2"), c, 1000))
        home = tmp_path / name
        home.mkdir()
        with store.writing(history_bars.database(home), Source.ARCHIVE) as opened:
            opened.days(line, bars)

        assert grid_adx_search.main(["ema_cross", "VUSA"], {"KESTREL2_DATA": str(home)}) == 0

        said = capsys.readouterr().out
        found = re.search(
            rf"Best row, chosen on the days before {days[at]}: (.+?)\. From {days[at]} it made "
            r"-?[\d,.]+%; holding the line made (-?[\d,.]+%)\.",
            said,
        )
        assert found, said
        held = float(bars[-1].close) / float(bars[at].open) * (1 - LEG) ** 2 - 1
        assert found[2] == f"{held:.1%}"
        chosen.append(found[1])
    assert chosen[0] == chosen[1]
