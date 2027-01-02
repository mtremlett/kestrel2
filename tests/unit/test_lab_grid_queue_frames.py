"""Known answers for the waiting list on every time frame the search writes."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_grid_queue import FAMILY, _days, _hours, _plant

from desk.spans import EPOCH, SPANS, Timed
from desk.store import Bar
from lab import grid_queue, history_bars


def _spaced(span: str) -> list[Timed]:
    """The hourly test's bars, each moved to its own mark of another span, oldest first."""
    every, anchor = SPANS[span].seconds, SPANS[span].anchor
    end = datetime(2025, 10, 30, tzinfo=UTC)
    last = end - timedelta(seconds=((end - EPOCH).total_seconds() - anchor) % every)
    return [
        replace(bar, span=span, start=last - timedelta(seconds=every * (1499 - at)))
        for at, bar in enumerate(_hours(1500))
    ]


def test_finds_on_the_longer_frames_reach_the_waiting_list_and_a_shorter_frames_lead_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two-hour, four-hour and weekly finds are listed, each with all 60 tries of the four files; a
    fifteen-minute lead is not, though its 15 tries count."""
    flat = Decimal(100)
    days = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    folder = tmp_path / "grind"
    folder.mkdir()
    for span in ("2h", "4h", "1wk", "15m"):
        made = tmp_path / span
        _plant(made, _spaced(span))
        (made / f"{FAMILY}-LSE-VUSA.jsonl").rename(folder / f"{FAMILY}-LSE-VUSA-{span}.jsonl")

    def reader(
        _home: Path, span: str = "daily", **_sealed: bool
    ) -> Callable[[object], Sequence[Bar | Timed]]:
        if span == "daily":
            return lambda _line: days
        return lambda _line: _spaced(span)

    monkeypatch.setattr(history_bars, "reader", reader)
    assert grid_queue.main([], {"KESTREL2_DATA": str(tmp_path)}) == 0
    listed = grid_queue.waiting(tmp_path / grid_queue.WAITING_FILE)
    assert set(listed) == {
        grid_queue.Entry(FAMILY, (21,), "LSE-VUSA", span, "fixed", 60)
        for span in ("2h", "4h", "1wk")
    }
