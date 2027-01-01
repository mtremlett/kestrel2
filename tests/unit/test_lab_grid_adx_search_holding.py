"""The search under the ADX filter sets its rows beside holding the line (RB-1114)."""

import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk import bars as store
from desk import venues
from desk.bars import Source
from desk.store import Bar
from lab import grid_adx_search, history_bars, universe
from lab.grid_search import LEG
from lab.worlds import YEAR


def test_the_filtered_search_says_how_many_rows_beat_holding_the_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    line = {each.symbol: each for each in universe.UNIVERSE}["VUSA"]
    end = history_bars.SEALED_TO
    days = venues.sessions(line.venue, end - timedelta(500), end)
    closes = 50 * np.cumprod(1 + np.random.default_rng(3).normal(0.0, 0.015, len(days)))
    bars = []
    for day, close in zip(days, closes, strict=True):
        c = Decimal(f"{close:.4f}")
        bars.append(Bar(day, c, c + Decimal("0.2"), c - Decimal("0.2"), c, 1000))
    with store.writing(history_bars.database(tmp_path), Source.ARCHIVE) as opened:
        opened.days(line, bars)
    monkeypatch.setattr(grid_adx_search, "spaced", lambda *_: ((5, 20), (10, 50)))

    assert grid_adx_search.main(["ema_cross", "VUSA"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    said = capsys.readouterr().out
    file = next((tmp_path / "grid_adx_search").glob("*.jsonl"))
    rows = [json.loads(text) for text in file.read_text("utf-8").splitlines()]
    grown = float(bars[-1].close) / float(bars[0].open) * (1 - LEG) ** 2
    holding = grown ** (YEAR / len(days)) - 1
    beat = sum(row[5] is not None and row[5] > holding for row in rows)
    assert f"holding the line {holding:.1%} a year" in said, said
    assert f"{beat} of {len(rows)} rows beat it" in said, said
