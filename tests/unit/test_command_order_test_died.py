"""An order test killed part-way never counts as that day's order test done."""

from __future__ import annotations

import shutil
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from test_conformance import MON, _run, _world

from desk import command, conformance
from lab import halting_replay


def test_an_order_test_killed_part_way_is_not_counted_as_done(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The folder copied while a run is going is what a killed run leaves: no run on record
    there, while the same run, once ended, counts."""
    _world(monkeypatch)
    data, killed = tmp_path / "data", tmp_path / "killed"
    data.mkdir()
    real = conformance.live

    def snapshot(*args: Any) -> list[str]:
        shutil.copytree(data, killed)  # what a process killed here leaves behind
        return real(*args)

    monkeypatch.setattr(conformance, "live", snapshot)
    assert _run(data, MON, "london") == 0
    after = MON.date() + timedelta(days=1)
    assert "newest conformance run" in command._tested(data / command.ROOT, after)
    with pytest.raises(ValueError, match="no conformance run on record"):
        command._tested(killed / command.ROOT, after)
    with pytest.raises(ValueError, match="no conformance run on record"):  # the replay too
        halting_replay._order_test(killed, MON.date())
