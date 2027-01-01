"""The night's log names the repair of dollar days apart from the source check."""

import time
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest

from desk import store
from desk.lines import POLLED_LINES, Line
from lab import source_audit, universe, universe_dollars


def test_the_dollar_day_repair_is_named_counted_and_timed_before_the_source_check_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """On a made-up clock each pound line's look for dollar days takes 700 seconds."""
    now = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    before: list[str] = []

    def looked(*_: object) -> list[date]:
        before.append(capsys.readouterr().out)
        now[0] += 700
        return []

    monkeypatch.setattr(universe_dollars, "_in_dollars", looked)
    monkeypatch.setattr(source_audit, "audit", lambda *_: (True, "checked"))

    def broker(lines: Sequence[Line], _: date) -> dict[Line, store.Answer]:
        return {line: () for line in lines}

    universe.nightly(tmp_path, date(2026, 11, 13), universe.SP500[:2], lambda *_: (), broker=broker)
    out = "".join(before) + capsys.readouterr().out
    total = sum(line.currency == "GBP" for line in POLLED_LINES)
    assert "night: dollar days begins\n" in before[0]
    assert "night stage: the source audit" not in before[0]
    for done in range(1, total + 1):
        assert f"night: dollar days: {done} of {total} lines done\n" in out
    took = f"night: dollar days took {700 * total} s\n"
    assert took in out
    assert out.index(took) < out.index("night stage: the source audit\n")
    assert out.count("night stage: the source audit\n") == 1
