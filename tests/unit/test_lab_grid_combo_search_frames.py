"""His combinations are searched on a time frame he names, not on days alone."""

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk import bars as desk_bars
from desk.spans import Timed
from lab import grid_combo_search, grid_walk, history_bars

FAMILIES = ["ema_cross", "price_vs_ema_vs_time", "roc", "rsi_trend_50"]


def _four_hours() -> tuple[Timed, ...]:
    """Two four-hour bars a weekday, a wandering price running into the sealed year."""
    day = history_bars.SEALED_TO - timedelta(700)
    steps = np.random.default_rng(7)
    price, out = 50.0, []
    while day <= history_bars.SEALED_TO + timedelta(10):
        for hour in (8, 12) if day.weekday() < 5 else ():
            price *= 1 + steps.normal(0.0004, 0.01)
            c = Decimal(f"{price:.4f}")
            start = datetime.combine(day, time(hour), UTC)
            out.append(Timed("4h", start, c, c + Decimal("0.2"), c - Decimal("0.2"), c, 1000))
        day += timedelta(1)
    return tuple(out)


def test_the_combinations_are_searched_over_a_lines_four_hour_bars_in_a_file_named_for_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    every = _four_hours()
    sealed = datetime.combine(history_bars.SEALED_TO + timedelta(1), time(), UTC)
    asked: list[datetime] = []

    def timed(*given: object) -> Sequence[Timed]:
        end = given[4]
        assert given[2] == "4h" and isinstance(end, datetime)
        asked.append(end)
        return tuple(b for b in every if b.start < end)

    class Never:
        def __init__(self, *_: object, **__: object) -> None:
            raise AssertionError("a four-hour search read the line's daily bars")

    monkeypatch.setattr(desk_bars, "timed", timed)
    monkeypatch.setattr(history_bars, "Daily", Never)
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert grid_combo_search.main(["VUSA", "4h", *FAMILIES], env) == 0
    assert asked == [sealed]
    folder = tmp_path / "grid_search"
    text = (folder / "combinations-LSE-VUSA-4h.json").read_text(encoding="utf-8")
    found = json.loads(text)
    assert sorted(found["settings"]) == sorted(FAMILIES)
    assert (found["tried"], found["total"]) == (5, 5)
    assert date.fromisoformat(found["last"][:10]) <= history_bars.SEALED_TO
    assert not (folder / "combinations-LSE-VUSA.json").exists()
    # the walk's read-back counts lines searched on days: a frame's file is no further line
    said = grid_walk.told(folder)
    assert said.startswith("0 lines searched") and "1 time-frame search not counted" in said
