"""The night's closing stages are timed as well as named."""

import time
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest

from desk import store
from desk.lines import Line
from lab import source_audit, universe


def test_the_night_says_how_long_its_source_check_and_its_noon_rates_and_members_took(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """On a made-up clock the source check takes 7 minutes, the noon rates 20 and members 1."""
    now = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])

    def took(seconds: float, said: str) -> str:
        now[0] += seconds
        return said

    monkeypatch.setattr(source_audit, "audit", lambda *_: (True, took(420, "checked")))

    def broker(lines: Sequence[Line], _: date) -> dict[Line, store.Answer]:
        return {line: () for line in lines}

    universe.nightly(
        tmp_path,
        date(2026, 11, 13),
        universe.SP500[:2],
        lambda *_: (),
        noon=lambda _: took(1200, "noon kept"),
        listed=lambda _: took(60, "members kept"),
        broker=broker,
    )
    out = capsys.readouterr().out
    assert "night: the source audit took 420 s\n" in out
    assert "night: noon rates and members took 1260 s\n" in out
