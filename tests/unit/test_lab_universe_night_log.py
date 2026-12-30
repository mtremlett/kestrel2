"""The night's log names its stages, how far it has got and where its time went."""

import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import venues
from desk.lines import Line
from desk.store import Bar
from lab import universe, universe_broker


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_the_nights_log_names_each_stage_how_far_it_is_and_where_the_time_went(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three lines, six minutes each at the archive: no ten minutes pass without a count."""
    lines = universe.SP500[:3]
    now = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    printed: list[str] = []
    before_third: list[str] = []

    def archive(line: Line, day: date) -> tuple[Bar, ...]:
        if line in lines:
            printed.append(capsys.readouterr().out)
            if line == lines[2]:
                before_third.append("".join(printed))
            now[0] += 360.0
            if line == lines[1]:  # a refused ask took its six minutes too
                raise OSError("slow, then refused")
        return _bars(line, day)

    write = universe_broker.write

    def slow_write(path: Path, line: Line, *rest: Any) -> None:
        now[0] += 60.0 if line == lines[2] else 0.0  # a minute that is not the archive's
        write(path, line, *rest)

    monkeypatch.setattr(universe_broker, "write", slow_write)
    universe.nightly(tmp_path, date(2026, 11, 13), lines, archive)
    out = "".join(printed) + capsys.readouterr().out
    assert "night stage: lines, 3 to refresh\n" in before_third[0]
    assert "night: lines 1 of 3 after 6 min\n" in before_third[0]
    assert "night: lines 2 of 3 after 12 min\n" in before_third[0]
    assert "night: lines 3 of 3 done in 19 min, 18 of them asking the archive\n" in out
    assert "night stage: reference series\n" in out
