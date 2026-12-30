"""The combination search runs on a held line off the research list (RB-829)."""

from __future__ import annotations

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

HELD = next(ln for ln in universe.WATCHLIST if ln.symbol == "3LGO")
FAMILIES = ["ema_cross", "price_vs_ema_vs_time", "roc", "rsi_trend_50"]


def _bars() -> list[Bar]:
    """A made-up wandering line of the held share, running into the sealed last year."""
    end = history_bars.SEALED_TO
    days = venues.sessions(HELD.venue, end - timedelta(900), end + timedelta(10))
    steps = np.random.default_rng(11).normal(0.0002, 0.01, len(days))
    out = []
    for day, close in zip(days, 50 * np.cumprod(1 + steps), strict=True):
        c = Decimal(f"{close:.4f}")
        out.append(Bar(day, c, c + Decimal("0.2"), c - Decimal("0.2"), c, 1000))
    return out


def test_the_combination_search_runs_on_a_held_line_off_the_research_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert HELD not in universe.UNIVERSE
    with store.writing(history_bars.database(tmp_path), Source.ARCHIVE) as opened:
        opened.days(HELD, _bars())

    env = {"KESTREL2_DATA": str(tmp_path)}
    assert grid_combo_search.main([HELD.symbol, *FAMILIES], env) == 0

    file = tmp_path / "grid_search" / "combinations-LSE-3LGO.json"
    found = json.loads(file.read_text(encoding="utf-8"))
    assert sorted(found["settings"]) == sorted(FAMILIES)
    assert (found["tried"], found["total"]) == (5, 5)
    assert "5 combinations tried of 5" in capsys.readouterr().out
    with pytest.raises(ValueError, match="NOPE"):
        grid_combo_search.main(["NOPE", *FAMILIES], env)
