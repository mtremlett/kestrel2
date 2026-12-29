"""His ADX filter is searched on a time frame he names, not on days alone."""

import json
from dataclasses import replace
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk import bars as desk_bars
from desk.spans import Timed
from lab import grid_adx_search, grid_search, history_bars, search_waves
from lab.worlds import YEAR


def _four_hours() -> tuple[Timed, ...]:
    """Two four-hour bars a weekday, a wandering price running into the sealed year."""
    day = history_bars.SEALED_TO - timedelta(500)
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


def test_the_filter_is_searched_over_a_lines_four_hour_bars_none_of_the_sealed_year(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    every = _four_hours()
    sealed = datetime.combine(history_bars.SEALED_TO + timedelta(1), time(), UTC)
    asked: list[object] = []

    def timed(*given: object) -> tuple[Timed, ...]:
        asked.append(given[2::2])
        return tuple(b for b in every if b.start < sealed)

    settings, filters = ((5, 21), (9, 21)), ((7, 10),)
    monkeypatch.setattr(desk_bars, "timed", timed)
    monkeypatch.setitem(grid_search.WHOLE_RANGES, "ema_cross", settings)
    monkeypatch.setattr(grid_adx_search, "FILTERS", filters)
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert grid_adx_search.main(["ema_cross", "VUSA", "4h"], env) == 0
    assert asked == [("4h", sealed)]
    held = search_waves.holding(timed(0, 0, "4h", 0, 0))  # a year of days, not of bars
    seen = [b for b in every if b.start < sealed]
    grown = float(seen[-1].close / seen[0].open) * (1 - grid_search.LEG) ** 2
    assert held == pytest.approx(grown ** (YEAR / len({b.start.date() for b in seen})) - 1)
    assert f"holding the line {held:.1%} a year" in capsys.readouterr().out
    file = tmp_path / "grid_adx_search" / "ema_cross-LSE-VUSA-4h.jsonl"
    rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    own = grid_adx_search.search("ema_cross", timed(0, 0, "4h", 0, 0), settings, filters)
    assert [(tuple(r[1]), r[2], r[3], r[4]) for r in rows] == [
        (r.setting, r.stop, len(r.trades), r.gain) for r in own.rows
    ]
    with pytest.raises(ValueError, match="1m"):
        grid_adx_search.main(["ema_cross", "VUSA", "1m"], env)
    # a week that started before the seal but runs into it is not read: nothing is left
    last = datetime.combine(sealed - timedelta(sealed.weekday() or 7), time(), UTC)
    every = (replace(every[0], span="1wk", start=last),)
    with pytest.raises(ValueError, match="no 1wk bar"):
        grid_adx_search.main(["ema_cross", "VUSA", "1wk"], env)
