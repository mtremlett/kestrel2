"""One command searches his combinations over a line of the store (RB-830)."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from desk import bars as store
from desk import venues
from desk.bars import Source
from desk.store import Bar
from lab import cell, grid_combo_search, history_bars, universe

VUSA = next(ln for ln in universe.UNIVERSE if (ln.symbol, ln.venue) == ("VUSA", "LSE"))
FAMILIES = ["ema_cross", "price_vs_ema_vs_time", "roc", "rsi_trend_50"]


def _bars(late: int) -> list[Bar]:
    """A wandering line that runs into the sealed last year; `late` seeds its later half alone."""
    end = history_bars.SEALED_TO
    days = venues.sessions("LSE", end - timedelta(900), end + timedelta(10))
    half = len(days) // 2 + 20
    early = np.random.default_rng(7).normal(0.0004, 0.01, half)
    later = np.random.default_rng(late).normal(0.0, 0.01, len(days) - half)
    out = []
    for day, close in zip(days, 50 * np.cumprod(1 + np.r_[early, later]), strict=True):
        c = Decimal(f"{close:.4f}")
        out.append(Bar(day, c, c + Decimal("0.2"), c - Decimal("0.2"), c, 1000))
    return out


def _run(home: Path, late: int) -> dict[str, Any]:
    with store.writing(history_bars.database(home), Source.ARCHIVE) as opened:
        opened.days(VUSA, _bars(late))
    assert grid_combo_search.main(["VUSA", *FAMILIES], {"KESTREL2_DATA": str(home)}) == 0
    file = home / "grid_search" / "combinations-LSE-VUSA.json"
    found: dict[str, Any] = json.loads(file.read_text(encoding="utf-8"))
    return found


def test_one_command_picks_each_familys_setting_on_early_years_and_judges_the_sets_on_later_ones(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = _run(tmp_path / "a", late=1)
    said = capsys.readouterr().out
    assert sorted(first["settings"]) == sorted(FAMILIES)  #: one setting a family
    assert (first["tried"], first["total"]) == (5, 5)  #: four families: four threes and a four
    assert "5 combinations tried of 5" in said and f"{len(first['kept'])} kept" in said, said
    assert first["last"] <= str(history_bars.SEALED_TO), "the sealed last year was read"
    assert first["first"] < first["cut"] < first["last"]
    for combo in first["kept"]:
        assert 3 <= len(combo) <= 5 and set(combo) <= set(FAMILIES)
    # other later years change what is kept, never which settings were picked before them
    other = _run(tmp_path / "b", late=2)
    assert other["settings"] == first["settings"] and other["cut"] == first["cut"]
    # fewer than three families is refused by name, for no combination can be made
    with pytest.raises(ValueError, match="3"):
        grid_combo_search.main(["VUSA", "roc"], {"KESTREL2_DATA": str(tmp_path / "a")})


def test_the_file_and_the_word_count_every_setting_tried_to_pick_the_parts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each family's best setting is the best of many: those looks are tries too, and a count
    that leaves them out makes a combination look luckier-proof than it is."""
    asked: list[int] = []
    family = cell.family

    def counted(name: str, bars: Any, settings: Any) -> Any:
        found = family(name, bars, settings)
        if len(settings) > 1:  # the picking; the one setting picked is asked again on its own
            asked.append(sum(len(stops) for stops in found))
        return found

    monkeypatch.setattr(cell, "family", counted)
    found = _run(tmp_path, late=1)
    said = capsys.readouterr().out
    assert len(asked) == len(FAMILIES) and sum(asked) > 100, asked
    assert found["picked_from"] == sum(asked), found
    assert found["tried"] == 5, "the combinations tried are counted as before"
    assert f"parts picked from {sum(asked)} settings and stops" in said, said
