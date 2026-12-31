"""An order test killed part-way is never the day's order test done."""

from __future__ import annotations

import shutil
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
import test_conformance as conf

from desk import command, conformance, running_parts
from desk import conformance_tape as tape

TUE = date(2026, 11, 17)


def test_an_order_test_killed_part_way_is_not_counted_as_done(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The desk's folder, copied while the run is going, is what a killed run leaves: the morning
    check finds no order test there, the run still seen going; ended clean, the run counts."""
    conf._world(monkeypatch)
    world, killed = tmp_path / "world", tmp_path / "killed"
    ny = (
        world / tape.RUNS_HOME / "trades-us-20261116-0000.csv"
    )  #: New York's own, so London's is the one asked
    ny.parent.mkdir(parents=True)
    ny.write_text("at,step\n", encoding="utf-8")
    real = conformance.live

    def copied(*args: Any) -> list[str]:
        failed = real(*args)
        shutil.copytree(world, killed)
        return failed

    monkeypatch.setattr(conformance, "live", copied)
    assert conf._run(world, conf.MON, "london") == 0
    later = conf.MON + timedelta(minutes=5)
    assert tape.running(killed / tape.RUNS_HOME, later) == "london"
    assert running_parts._going(killed / tape.RUNS_HOME, later)
    with pytest.raises(ValueError, match="^there is no conformance run on record in London$"):
        command._tested(killed / command.ROOT, TUE)
    assert "newest conformance run" in command._tested(world / command.ROOT, TUE)
