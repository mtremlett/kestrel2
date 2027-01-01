"""The A-GATE's restart and lost broker link drills, rehearsed and dated by the nightly run."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn

import pytest

from desk import command, simcitycmd
from desk.broker import Pretend

FIRST = datetime(2026, 12, 28, 23, 0, tzinfo=UTC)
SECOND, THIRD = FIRST.replace(day=29), FIRST.replace(day=30)


def _kept(root: Path) -> list[tuple[str, str]]:
    """The day and the name of each drill on the record, in order."""
    path = root / "drills_kept.csv"
    rows = path.read_text("utf-8").splitlines() if path.exists() else []
    return [(row.split(",")[0], row.split(",")[1]) for row in rows if row.startswith("2026")]


def test_each_full_night_dates_a_restart_drill_and_a_lost_link_drill_and_a_broken_one_is_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    env, root = {"KESTREL2_DATA": str(tmp_path)}, tmp_path / command.ROOT
    root.mkdir(parents=True, exist_ok=True)
    lived: list[int] = []

    def green(*_: object) -> tuple[bool, str]:
        lived.append(1)
        return False, "SIMCITY GREEN"

    def dies(*_: object) -> NoReturn:
        raise RuntimeError("the worlds died")

    monkeypatch.setattr(simcitycmd, "_lived", green)
    assert simcitycmd.main(["--full"], env, lambda: FIRST) == 0
    first = [
        ("2026-12-28", "restart"),
        ("2026-12-28", "lost broker link"),
        ("2026-12-28", "go flat"),
        ("2026-12-28", "second login"),
    ]
    assert sorted(_kept(root)) == sorted(first), "a full night dated no drill"

    monkeypatch.setattr(simcitycmd, "_lived", dies)
    with pytest.raises(RuntimeError, match="the worlds died"):
        simcitycmd.main(["--full"], env, lambda: SECOND)
    both = first + [
        ("2026-12-29", "restart"),
        ("2026-12-29", "lost broker link"),
        ("2026-12-29", "go flat"),
        ("2026-12-29", "second login"),
    ]
    assert sorted(_kept(root)) == sorted(both), "worlds that died took the drills with them"

    monkeypatch.setattr(simcitycmd, "_lived", green)
    monkeypatch.setattr(Pretend, "report", lambda *_: None)  #: a buy it holds is sent again
    capsys.readouterr()
    assert simcitycmd.main(["--full"], env, lambda: THIRD) != 0
    said = capsys.readouterr().out
    assert "restart" in said and "lost broker link" in said, said
    assert len(lived) == 2, "a broken drill stopped the night's worlds"
    both += [("2026-12-30", "go flat"), ("2026-12-30", "second login")]  #: one send
    assert sorted(_kept(root)) == sorted(both), "a broken drill was dated as passed"

    monkeypatch.setattr(Pretend, "report", dies)  #: a drill that dies is told, not the night
    assert simcitycmd.main(["--full"], env, lambda: THIRD) != 0
    assert "it died: RuntimeError" in capsys.readouterr().out and len(lived) == 3
