"""The store fill's own measure of how fast the broker answers its pages."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import pytest
from test_store_fill import Rig

from desk import backfill, store_fill
from desk.store import Refused


@pytest.fixture
def rig(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Rig:
    """The store fill's own rig, its daily sources and held depth out of reach as there."""
    gives_none = lambda _line, _day: Refused("not reached")  # noqa: E731
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: gives_none)
    monkeypatch.setattr(backfill, "_archive", gives_none)
    monkeypatch.setattr(store_fill, "firsts", lambda _home: {})
    made = Rig(tmp_path / "rig")
    made.plant()
    return made


@pytest.mark.parametrize("last_page", ["answered", "unanswered", "cut"])
def test_a_batch_keeps_the_seconds_its_pages_took_and_the_pages_answered_a_minute(
    rig: Rig, last_page: str
) -> None:
    """His 23 Dec (RB-700): the time runs to the last page answered or given up."""

    def slow(ask: Any) -> Any:
        rig.clock[0] += 2.0
        if len(rig.asked) < 18 or last_page == "answered":
            return rig.broker(ask)
        if last_page == "cut":  # the fetch never returns: given up at the batch's time
            rig.clock[0] += 100_000
            threading.Event().wait()
        return Refused("no answer in 120 s")

    rig.pages, rig.answer = 3, slow  # six owed spans, three pages each
    said = rig.run()
    row = rig.rows[-1]
    heard = 18 if last_page == "answered" else 17
    took = 100_036.0 if last_page == "cut" else 36.0
    speed = round(heard * 60 / took)
    assert len(rig.asked) == 18, rig.asked
    assert (row.get("fetch_seconds"), row.get("pages_a_minute")) == (took, speed), row
    assert f"{speed} pages a minute" in said, said
