"""The store batch beside a writer held over two seconds: it ends and no roll follows."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from test_store_fill import NIGHT, Rig

from desk import backfill, history_write, store_fill
from desk.lines import Line
from desk.store import Refused


@pytest.fixture
def rig(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Rig:
    """The store fill's own rig, its daily sources and held depth out of reach as there."""
    gives_none = lambda _line, _day: Refused("not reached")  # noqa: E731
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: gives_none)
    monkeypatch.setattr(backfill, "_archive", gives_none)
    monkeypatch.setattr(store_fill, "firsts", lambda _home: {})
    (tmp_path / "rig").mkdir()
    made = Rig(tmp_path / "rig")
    made.plant()
    return made


def test_a_write_that_holds_the_writer_over_two_seconds_ends_the_batch_and_no_roll_follows(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    real, roll, written = history_write.keeper, history_write.roll, list[str]()

    def noted(path: Path, ln: Line, now: datetime, since: datetime) -> int:
        written.append("roll")
        return roll(path, ln, now, since)

    def slow(path: Path, units: Any) -> Any:
        inner = real(path, units)

        def keep(ln: Line, frame: str, got: Any) -> int:
            written.append(ln.symbol)
            done = inner(ln, frame, got)
            rig.clock[0] += 2.5
            return done

        return keep

    monkeypatch.setattr(history_write, "keeper", slow)
    monkeypatch.setattr(history_write, "roll", noted)
    said = rig.run()
    row = rig.rows[-1]
    assert len(written) - written.count("roll") == 1 and written[-1] != "roll"  # none follows
    assert "2.5 s" in row["ended"] and "ENDED" in said
    assert row["slowest_page"] == 2.5


def test_a_roll_that_holds_the_writer_over_two_seconds_ends_the_batch_and_that_line_is_skipped(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    real, rolled = history_write.roll, []

    def slow(path: Path, ln: Line, now: datetime, since: datetime) -> int:
        rolled.append(ln.symbol)
        rig.clock[0] += 3.0
        return real(path, ln, now, since)

    monkeypatch.setattr(history_write, "roll", slow)
    rig.run()
    first = rolled[0]
    assert len(rolled) == 1 and "roll of" in rig.rows[-1]["ended"]
    assert rig.rows[-1]["slowest_roll"] == 3.0
    assert [k for k in rig.notes()["quiet"] if k.endswith(f"{first}/roll")]
    rolled.clear()
    rig.run(NIGHT + timedelta(days=1))
    assert first not in rolled
