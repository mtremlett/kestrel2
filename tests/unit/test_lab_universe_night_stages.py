"""The night's log tells slow from stuck: each stage, its count and its time."""

import itertools
import re
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import venues
from desk.lines import EVERY_DAY_SERIES, Line
from desk.store import Bar
from lab import universe

DAY = date(2026, 11, 13)


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_the_night_names_each_stage_counts_its_lines_and_says_how_long_it_took(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """On a clock where every line takes over ten minutes, every line is counted."""
    monkeypatch.setattr(universe, "FUNDS_ADJUSTED", universe.FUNDS_ADJUSTED[:2])
    monkeypatch.setattr(universe, "SHARES_ADJUSTED", ())
    monkeypatch.setattr(universe, "LONDON_ADJUSTED", ())
    monkeypatch.setattr(universe, "REFERENCE_SERIES", universe.REFERENCE_SERIES[:2])
    ticks = itertools.count(0, 601)
    monkeypatch.setattr(time, "monotonic", lambda: float(next(ticks)))
    lines = universe.SP500[:3]
    series = (*universe.REFERENCE_SERIES, *EVERY_DAY_SERIES)
    log: list[str] = []
    seen: dict[str, str] = {}

    def heard(stage: str) -> None:
        log.append(capsys.readouterr().out)
        seen.setdefault(stage, "".join(log))

    def ask(line: Line, day: date) -> tuple[Bar, ...]:
        heard("reference series" if line in series else "refresh")
        return _bars(line, day)

    def whole(line: Line, day: date, **_: date) -> tuple[Bar, ...]:
        heard("reference series" if line in series else "with dividends")
        return _bars(line, day)

    said = universe.nightly(tmp_path, DAY, lines, ask, whole=whole)
    log.append(capsys.readouterr().out)
    out = "".join(log)
    assert "3 lines refreshed" in said
    for stage, total in (("refresh", 3), ("with dividends", 2), ("reference series", 3)):
        assert f"night: {stage} begins\n" in seen[stage], f"{stage} is named before its first ask"
        for done in range(1, total + 1):
            assert f"night: {stage}: {done} of {total} lines done\n" in out
        assert re.search(rf"night: {stage} took \d+ s\n", out), f"{stage} is timed"
