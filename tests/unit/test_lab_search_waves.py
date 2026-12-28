"""RB-1114: the search goes in waves, a whole neighbourhood of settings a line, one family first."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import orders
from lab import cell, grid_search, plateau, rung, search_waves, universe
from lab.presets import STOP_BLOCKS

EMA = "price_vs_ema_vs_time"


@pytest.mark.parametrize("family", search_waves.GRIDS)
def test_every_familys_neighbourhood_can_show_a_plateau_inside_his_ranges(family: str) -> None:
    """Were every setting to pass, one would stand on a plateau, z-score, RSI mean reversion and EMA
    pullback too; and no value leaves the family's own range."""
    grid = search_waves.GRIDS[family]
    marks: dict[plateau.Setting, rung.Verdict] = {}
    for setting in search_waves.settings(family):
        named = cell.Cell(EMA, universe.UNIVERSE[0], date.min, date.max)
        object.__setattr__(named, "strategy", f"{family}{setting}")
        key = cell.Key(named, "waves", "waves")
        marks[setting] = rung.Verdict(key, orders.BROKER, (), Decimal(3), rung.Answer.PASS, ())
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


def _keep(folder: Path, name: str, yearly: dict[int, float]) -> None:
    """A kept file as the search writes it: each setting's yearly return under the first stop,
    a tenth lower under the second, and not worked out under the last; then a line half written."""
    first, second, last = [stop.value for stop in STOP_BLOCKS]
    text = json.dumps(f"{EMA} planted") + "\n"
    for length, got in yearly.items():
        rows = [
            [[length], first, [], got, got, 0.1, 1.0, ""],
            [[length], second, [], got - 0.1, got - 0.1, 0.1, 0.5, ""],
            [[length], last, [], None, None, None, None, "not called"],
        ]
        text += json.dumps(rows) + "\n"
    (folder / f"{EMA}-{name}.jsonl").write_text(text + "[[[5", encoding="utf-8")


def test_a_waves_results_are_told_across_tickers_and_ticker_by_ticker_on_each_time_frame(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-1114, his 28 Dec: a wave's results on every time frame, all tickers and each ticker."""
    folder = tmp_path / "grind"
    folder.mkdir()
    _keep(folder, "US-AAA", {5: 0.301, 6: 0.102, 12: 0.907, 7: 0.6})  # 12: an older look's
    _keep(folder, "US-BBB", {5: -0.2, 6: 0.083, 12: 0.907})
    _keep(folder, "LSE-CCC", {5: -0.2, 6: 0.094, 12: 0.907})
    _keep(folder, "US-AAA-1h", {5: 0.045, 6: 0.021})
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert search_waves.main([EMA], env) == 0
    said = capsys.readouterr().out
    assert "chosen on its own days" in said
    assert "90.7%" not in said, "a setting outside the wave's neighbourhood was ranked"
    lines = said.splitlines()
    at = {f: next(n for n, s in enumerate(lines) if s.startswith(f"{f}:")) for f in ("daily", "1h")}
    assert at["daily"] < at["1h"]
    daily, hourly = lines[at["daily"] : at["1h"]], lines[at["1h"] :]

    across = next(s for s in daily if "all tickers" in s)
    first = next(iter(STOP_BLOCKS)).value
    assert "(6,)" in across and first in across and "9.4%" in across and "3 of 3" in across, across
    own = [s for s in daily if any(name in s for name in ("AAA", "BBB", "CCC"))]
    assert [next(n for n in ("AAA", "BBB", "CCC") if n in s) for s in own] == ["AAA", "CCC", "BBB"]
    assert "(7,)" in own[0] and "60.0%" in own[0], own
    assert any("30 tries" in s for s in daily), daily

    across = next(s for s in hourly if "all tickers" in s)
    assert "(5,)" in across and "4.5%" in across and "1 of 1" in across, across
    assert any("6 tries" in s for s in hourly), hourly

    for refused in ("no_such_wave", "ema_cross"):
        with pytest.raises(ValueError, match=refused):
            search_waves.main([refused], env)
