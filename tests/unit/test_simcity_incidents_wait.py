"""simcity_incidents: the four drills of a held database share one held write, and still judge."""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from desk import bars, simcity_incidents

DAY = date(2026, 12, 15)
REFUSED = (  #: each must end in the named wait
    (simcity_incidents.AUDIT_WAIT, simcity_incidents.audit_waits),
    (simcity_incidents.LIVE_WAIT, simcity_incidents.keeper_live_wait),
    (simcity_incidents.ROLL_WAIT, simcity_incidents.keeper_roll_wait),
)
DRILLS = (*REFUSED, (simcity_incidents.ROUND_LOCK, simcity_incidents.round_beside_lock))


def _life(folder: Path, kept: dict[str, bool], lived: list[date]) -> SimpleNamespace:
    """A life that only writes down what each drill promised and the day it then lived."""
    folder.mkdir()
    return SimpleNamespace(desk=folder, promise=kept.__setitem__, live=lived.append)


def test_the_four_drills_of_a_held_database_share_one_held_write_and_each_still_judges(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Each drill keeps its promise and lives its day, the wait's limit is put back, and with the
    door's name for the wait taken off each refusal ends in the bare lock. One write is held in
    one place, and the module is shorter for it."""
    kept, lived, limit = dict[str, bool](), list[date](), bars.WAIT
    for _, drill in DRILLS:
        drill(_life(tmp_path / drill.__name__, kept, lived), DAY)  # type: ignore[arg-type]
    assert kept == {promise: True for promise, _ in DRILLS} and lived == [DAY] * 4
    assert limit == bars.WAIT
    with monkeypatch.context() as bare:
        bare.setattr(bars, "named", lambda _file, _seconds: contextlib.nullcontext())
        for _, drill in REFUSED:
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                drill(_life(tmp_path / f"bare-{drill.__name__}", {}, []), DAY)  # type: ignore[arg-type]
    source = Path(simcity_incidents.__file__).read_text(encoding="utf-8")
    assert source.count("BEGIN IMMEDIATE") == 1, "the held write is written out more than once"
    assert len(source.splitlines()) <= 820, "the copies are still here: 838 lines before"
