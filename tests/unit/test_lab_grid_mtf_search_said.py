"""The hourly pairs command says its best pair beside holding the line (RB-611)."""

from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_grid_mtf_search_command import VUSA, _closes

from desk import bars as store
from desk import venues
from desk.bars import Source
from desk.spans import Timed
from desk.store import Bar
from lab import grid_mtf_search, history_bars
from lab.grid_search import LEG


def _planted(home: Path, closes: list[Decimal]) -> tuple[list[Timed], list[Bar]]:
    end = history_bars.SEALED_TO
    days = list(venues.sessions("LSE", end - timedelta(150), end))
    daily = [Bar(d, c, c, c, c, 1000) for d, c in zip(days, closes, strict=False)]
    hours = [
        Timed("1h", datetime.combine(d, time(h), UTC), c, c, c, c, 10)
        for d, c in zip(days, closes, strict=False)
        for h in (10, 11, 12, 13)
    ]
    with store.writing(history_bars.database(home), Source.ARCHIVE) as opened:
        opened.days(VUSA, daily)
        opened.timed(VUSA, "1h", hours)
    return hours, daily


def test_the_pairs_command_says_its_best_pair_beside_holding_the_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    hours, daily = _planted(tmp_path, _closes(200))

    assert grid_mtf_search.main(["VUSA"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    want = grid_mtf_search.search(hours, [b.day for b in daily], [float(b.close) for b in daily])
    best = max(want.rows, key=lambda row: row.earlier or 0.0)
    later = [bar for bar in hours if bar.start.date() >= want.cut]
    held = (1 - LEG) ** 2 * float(later[-1].close / later[0].open) - 1
    said = capsys.readouterr().out
    assert "chosen on the earlier half" in said, said
    assert all(str(part) in said for part in best.pair), said
    assert f"under the {best.stop} stop" in said and f"{best.later:.1%}" in said, said
    assert "holding the line" in said and f"{held:.1%}" in said, said


def test_a_line_no_pair_bought_on_in_the_earlier_half_has_no_best_pair(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _planted(tmp_path, [Decimal(100)] * 200)
    assert grid_mtf_search.main(["VUSA"], {"KESTREL2_DATA": str(tmp_path)}) == 0
    said = capsys.readouterr().out
    assert "none can be called best" in said and "chosen" not in said, said
