"""A store batch outlives a search for missing days that runs out of its reading time."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
from test_store_fill import NIGHT, Rig, no_daily_source, rig

from desk import store_fill

__all__ = ["no_daily_source", "rig"]


def test_a_hole_search_out_of_time_leaves_the_batch_to_go_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """29 Dec 2026: the search was stopped at its read limit and the whole batch with it."""
    rig.run()
    kept = rig.notes()["holes"]

    def stopped(_home: Path, _since: date | None = None) -> dict[tuple[str, str], dict[str, date]]:
        raise TimeoutError("read of market_history.db ran past 120.0 seconds")

    monkeypatch.setattr(store_fill, "holes", stopped)
    said = rig.run(NIGHT + timedelta(days=1))
    assert "HOLE SEARCH NOT FINISHED" in said
    assert "HOLES OWED: none" not in said  #: not known is never none
    assert rig.notes()["holes"] == kept
