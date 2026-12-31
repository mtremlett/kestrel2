"""The store fill asks for every newest bar before it asks for any older history."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pytest
from test_store_fill import OLD, Rig

from desk import backfill, store_fill
from desk.store import Refused


def test_every_newest_bar_ask_goes_out_before_any_older_history_ask(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gives_none = lambda _line, _day: Refused("not reached")  # noqa: E731
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: gives_none)
    monkeypatch.setattr(backfill, "_archive", gives_none)
    held_from: dict[tuple[str, str], dict[str, date]] = {("LSE", "IITU"): {"15m": OLD.date()}}
    monkeypatch.setattr(store_fill, "firsts", lambda _home: held_from)
    rig = Rig(tmp_path)
    rig.plant()
    older: list[bool] = []

    def noted(ask: Any) -> Any:
        older.append(ask.since < OLD.date())  # only older history is asked from before the store
        return rig.broker(ask)

    rig.answer = noted
    rig.run()
    assert True in older and False in older, rig.asked
    assert older == sorted(older), list(zip(rig.asked, older, strict=True))
