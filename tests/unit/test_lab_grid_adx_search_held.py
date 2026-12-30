"""The trend-strength filter search runs on a held line off the research list (RB-829)."""

from __future__ import annotations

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

HELD = next(ln for ln in universe.WATCHLIST if ln.symbol == "3LGO")


def _bars() -> list[Bar]:
    """A made-up wandering line of the held share, running into the sealed last year."""
    end = history_bars.SEALED_TO
    days = venues.sessions(HELD.venue, end - timedelta(900), end + timedelta(10))
    steps = np.random.default_rng(13).normal(0.0002, 0.01, len(days))
    out = []
    for day, close in zip(days, 50 * np.cumprod(1 + steps), strict=True):
        c = Decimal(f"{close:.4f}")
        out.append(Bar(day, c, c + Decimal("0.2"), c - Decimal("0.2"), c, 1000))
    return out


def test_a_held_line_off_the_research_list_is_searched_under_the_filter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(grid_adx_search, "spaced", lambda *_: ((5, 20), (10, 50)))
    assert HELD not in universe.UNIVERSE
    with store.writing(history_bars.database(tmp_path), Source.ARCHIVE) as opened:
        opened.days(HELD, _bars())

    env = {"KESTREL2_DATA": str(tmp_path)}
    assert grid_adx_search.main(["ema_cross", HELD.symbol], env) == 0

    file = tmp_path / "grid_adx_search" / "ema_cross-LSE-3LGO.jsonl"
    assert file.exists(), "the line's tries are kept in its own file"
    said = capsys.readouterr().out
    assert "tries:" in said and "rows beat it" in said, said
    with pytest.raises(ValueError, match="NOPE"):
        grid_adx_search.main(["ema_cross", "NOPE"], env)
