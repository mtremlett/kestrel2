"""The quality record: one line a run, a red one checked again by the greenkeeper."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import backfill, bars, command, quality
from desk.lines import LINES
from desk.quality_kinds import Finding, Kind
from desk.store import Bar, Refused

SPY = next(line for line in LINES if line.symbol == "SPY")
NIGHT = datetime(2026, 11, 17, 23, 45, tzinfo=UTC)


def test_a_record_left_red_by_a_silent_broker_is_checked_again_by_the_next_pass_and_a_wrong_close_stays_red(  # noqa: E501
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The night of the 11 December session: 22 traded lines unheard, the record left red."""
    day, price = date(2026, 11, 17), Decimal(600)
    held = Bar(day, price, price, price, price, 1000)
    answers: list[Any] = [Refused("SPY: no 1d bars heard in 30 s of asking")]
    asked: list[date] = []

    def broker(_line: object, when: date) -> Any:
        asked.append(when)
        return answers[-1]

    monkeypatch.setattr(quality, "LINES", (SPY,))
    monkeypatch.setattr(quality, "_last_session", lambda _line, _now: day)
    monkeypatch.setattr(bars, "daily", lambda _path, _line, **_kw: (held,))
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: broker)
    monkeypatch.setattr(quality, "monitor", lambda *_a: Finding("green", Kind.FRESH))
    record = tmp_path / "quality.record"

    def passes(hours: int) -> list[str]:
        quality.run(tmp_path, NIGHT + timedelta(hours=hours))
        return record.read_text("utf-8").splitlines()

    quality.record_run(tmp_path, broker, NIGHT)
    with pytest.raises(ValueError, match="RED: SPY"):
        command._record(tmp_path, "quality.record")
    assert passes(1)[-1].startswith("RED: SPY")  # still silent: still red

    answers.append([replace(held, close=price + 60)])
    assert "held close" in passes(2)[-1]  # heard, and the close is wrong: red

    answers.append([held])
    kept = passes(3)
    assert kept[-1] == "green at 2026-11-18T02:45Z", "a red record was never checked again"
    assert kept[0].startswith("RED: SPY")  # the red line stays on the record
    assert command._record(tmp_path, "quality.record") == kept[-1]

    before = len(asked)
    assert passes(4) == kept and len(asked) == before  # green: asked no more that night
