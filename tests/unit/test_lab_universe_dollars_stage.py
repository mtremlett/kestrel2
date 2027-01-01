"""The night's mend of the dollar days is a named, timed stage of its own."""

import time
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest

from desk import store
from desk.lines import Line
from lab import source_audit, universe, universe_broker, universe_dollars


def test_the_night_names_and_times_its_dollar_days_mend_before_its_source_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """On a made-up clock the mend of the dollar days takes 9 minutes."""
    now = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])

    def mend(*_: object) -> str:
        universe_broker.say("mending")
        now[0] += 540
        return ""

    monkeypatch.setattr(universe_dollars, "mend", mend)
    monkeypatch.setattr(source_audit, "audit", lambda *_: (True, "checked"))

    def broker(lines: Sequence[Line], _: date) -> dict[Line, store.Answer]:
        return {line: () for line in lines}

    universe.nightly(tmp_path, date(2026, 11, 13), universe.SP500[:2], lambda *_: (), broker=broker)
    out = capsys.readouterr().out
    named, took = (
        "night stage: the dollar days' mend\n",
        "night: the dollar days' mend took 540 s\n",
    )
    audit = "night stage: the source audit\n"
    assert out.index(named) < out.index("mending\n") < out.index(took) < out.index(audit)
    assert out.count(audit) == 1
