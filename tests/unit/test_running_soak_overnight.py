"""A day-trading test share that missed its sale is sold the next session, not at its close."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_running import MON

from desk import book, intraday, running_parts, venues
from desk.broker import Fill


def test_a_test_share_held_from_an_earlier_day_is_owed_its_sale_once_the_market_is_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_stay": object})
    today = MON.date()
    morning = venues.hours("LSE", today).open + timedelta(minutes=30)
    friday = today - timedelta(days=3)
    for name, bought, owed in (("old", friday, 1), ("new", today, 0)):
        root = tmp_path / name
        root.mkdir()
        oid = f"{bought:%Y%m%d}-zoo_stay-IITU-0805"
        book._record(root, [Fill("b.01", oid, "IITU", 1, Decimal(37), bought)])
        assert len(running_parts.soak_held(root, morning)) == owed, name
    last = venues.hours("LSE", today).close - timedelta(minutes=3)
    ids = [running_parts.soak_held(tmp_path / "old", at)[0].order_id for at in (morning, last)]
    assert ids[0] != ids[1], "the morning's sale would stand for the close's after a new buy"
