"""The store fill's own reads, each timed out in turn: it is named, and what landed is kept."""

from __future__ import annotations

import json
import sqlite3
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_store_fill import NIGHT, OLD, TR, A, Rig

from desk import store_fill

NEWEST, FIRST, HOLE = "max(at)", "n NOT NULL AND span IN (?", "SELECT 1 FROM bar WHERE venue = ?"
KEPT = ["LSE", TR.symbol, "30m", "2026-11-20"]  #: a hole an earlier pass found, still owed


class _Cut:
    """The store's connection, whose `nth` read holding `part` runs past its time."""

    Error, OperationalError = sqlite3.Error, sqlite3.OperationalError

    def __init__(self, part: str, nth: int) -> None:
        self.part, self.left = part, nth

    def connect(self, *args: Any, **kwargs: Any) -> Any:
        db = sqlite3.connect(*args, **kwargs)

        def execute(sql: str, *rest: Any) -> Any:
            if self.part in sql:
                self.left -= 1
                if self.left == 0:
                    raise sqlite3.OperationalError("interrupted")
            return db.execute(sql, *rest)

        quiet = lambda *_: None  # noqa: E731 - no handler: the cut is planted, never timed
        return SimpleNamespace(execute=execute, close=db.close, set_progress_handler=quiet)


#: the read cut, the words that hold it, which of them by count (two files a read), its name told
CUTS = {
    "the first look": (NEWEST, 1, "newest bars"),
    "the look after the daily bars": (NEWEST, 3, "newest bars"),
    "the first held days": (FIRST, 1, "first bars"),
    "a kept hole checked again": (HOLE, 1, "hole LSE/IITU/30m"),
    "the look after the batch": (NEWEST, 5, "newest bars"),
}


@pytest.mark.parametrize("cut", CUTS)
def test_store_fill_names_a_read_cut_at_its_time_and_keeps_what_the_batch_landed(
    cut: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    part, nth, name = CUTS[cut]
    rig = Rig(tmp_path)
    rig.plant()
    (tmp_path / "greenkeeper-store.json").write_text(
        json.dumps({"holes": {"day": f"{NIGHT.date() - timedelta(1)}", "found": [KEPT]}}), "utf-8"
    )

    def brought(_home: Path, _seen: Any, _due: Any, _given: Any, notes: Any, *_: Any) -> int:
        rig.put(rig.long, "daily", A, NIGHT.date())
        notes["daily"]["US/A/daily"] = {"on": f"{NIGHT.date()}"}
        return 1

    monkeypatch.setattr(store_fill, "dailies", brought)
    monkeypatch.setattr(store_fill, "READ_SECONDS", -1.0)  # an interrupted read is a late one
    planted = _Cut(part, nth)
    monkeypatch.setattr(store_fill, "sqlite3", planted)
    try:
        told = rig.run()
    except TimeoutError as lost:
        pytest.fail(f"{cut}: the batch is lost to a read it does not name: {lost}")
    assert planted.left <= 0, f"{cut}: the read was never made"
    assert "FAULT" in told and name in told, f"{cut}: the read is not named: {told}"
    if cut == "the first look":
        assert rig.asked == [] and rig.notes()["holes"]["found"] == [KEPT]
        return
    assert rig.notes()["daily"]["US/A/daily"], "the daily bars brought are kept in the notes"
    if cut != "the look after the daily bars":
        assert rig.rows and rig.rows[-1]["bars"] > 0, f"{cut}: what landed is not in the record"
    if cut == "a kept hole checked again":
        assert KEPT in rig.notes()["holes"]["found"], "a hole not checked is still owed"


def test_store_fill_says_no_read_was_cut_when_none_was(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.plant()
    told = rig.run()
    assert rig.rows[-1]["bars"] > 0 and OLD < NIGHT
    assert "FAULT" not in told and "newest bars" not in told and "first bars" not in told
