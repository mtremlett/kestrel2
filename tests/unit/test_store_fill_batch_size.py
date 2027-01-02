"""A full batch of the store fill holds the pages the broker's measured pace can answer."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_store_fill import Rig

from desk import backfill, store_fill
from desk.store import Refused


def test_a_full_batch_takes_all_it_owes_when_the_brokers_pace_fits_it_in_its_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gives_none = lambda _line, _day: Refused("not reached")  # noqa: E731
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: gives_none)
    monkeypatch.setattr(backfill, "_archive", gives_none)
    monkeypatch.setattr(store_fill, "firsts", lambda _home: {})
    rig = Rig(tmp_path)
    rig.plant()
    nothing: Any = lambda _ask: ()  # noqa: E731
    rig.pages, rig.answer = 1000, nothing  # six owed spans: 6,000 pages, 15 minutes at 400 a minute
    rig.run()
    assert len(rig.asked) == 6000, f"{len(rig.asked)} of 6000 pages went out"
