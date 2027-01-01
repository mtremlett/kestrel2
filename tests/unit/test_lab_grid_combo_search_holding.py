"""The combination search says what the line itself gained over the later days (RB-1114)."""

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
from lab import grid_combo_search, history_bars, universe

FAMILIES = ("roc", "obv", "ema_cross")


def test_the_combinations_file_and_words_say_what_holding_the_line_gained(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    line = {each.symbol: each for each in universe.UNIVERSE}["VUSA"]
    end = history_bars.SEALED_TO
    days = venues.sessions(line.venue, end - timedelta(900), end)
    closes = 50 * np.cumprod(1 + np.random.default_rng(7).normal(0.0004, 0.01, len(days)))
    bars = []
    for day, close in zip(days, closes, strict=True):
        c = Decimal(f"{close:.4f}")
        bars.append(Bar(day, c, c + Decimal("0.2"), c - Decimal("0.2"), c, 1000))
    with store.writing(history_bars.database(tmp_path), Source.ARCHIVE) as opened:
        opened.days(line, bars)

    assert grid_combo_search.main(["VUSA", *FAMILIES], {"KESTREL2_DATA": str(tmp_path)}) == 0

    said = capsys.readouterr().out
    file = tmp_path / "grid_search" / "combinations-LSE-VUSA.json"
    found = json.loads(file.read_text("utf-8"))
    cut = next(bar for bar in bars if str(bar.day) == found["cut"])
    assert "holding_later" in found, sorted(found)
    assert found["holding_later"] == pytest.approx(float(bars[-1].open) / float(cut.open) - 1)
    assert "holding the line" in said, said
