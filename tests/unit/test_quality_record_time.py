"""The daily price check stops at its own time and says which lines it never asked."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from desk import quality
from desk.lines import LINES, Line
from desk.store import Bar


def test_the_daily_price_check_stops_at_its_time_and_names_the_lines_not_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spent = [0.0]
    asked: list[str] = []
    monkeypatch.setattr("desk.quality.clocks.monotonic", lambda: spent[0])

    def slow(line: Line, _: date) -> tuple[Bar, ...]:
        asked.append(line.symbol)
        spent[0] += 300.0
        return ()

    lines = LINES[:20]
    now = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
    red = quality.check_records(tmp_path / "bars.db", lines, slow, now)
    assert asked and spent[0] <= quality.MONITOR_SECONDS, f"{len(asked)} lines asked"
    said = "; ".join(why for why in red if "not asked" in why)
    assert all(line.symbol in said for line in lines[len(asked) :]), said
