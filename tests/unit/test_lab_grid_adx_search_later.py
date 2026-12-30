"""The filtered search tells its best setting on days it was not chosen on."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk.store import Bar
from lab import grid_adx_search

START = date(2020, 1, 6)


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
        best = [line for line in said.splitlines() if line.startswith("best chosen on the days to")]
        assert len(best) == 1 and str(bars[199].day) in best[0].split(";")[0]
        assert f"on the later days from {bars[200].day}" in best[0]
        chosen.append(best[0].split(";")[0])
        told.append(best[0].split(";")[1])
    assert chosen[0] == chosen[1] and told[0] != told[1]
