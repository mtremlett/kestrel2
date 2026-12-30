"""The Trading 212 tracker has one job: his live holdings and the plan of each (Part of RB-1208)."""

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from desk import t212, t212_track

BOUGHT = datetime(2026, 11, 9, 16, tzinfo=UTC)


def _account(unit: str, price: str) -> Any:
    """A pretend live account holding ten shares of one line quoted in that unit."""
    held = t212.Holding("TSTl_EQ", Decimal(10), Decimal(price), Decimal(price), BOUGHT)
    names = {"TSTl_EQ": ("GB00BH4HKS39", unit)}
    return SimpleNamespace(instruments=lambda: names, holdings=lambda: (held,))


def test_the_tracker_plans_his_live_holdings_and_the_report_by_hand_is_gone() -> None:
    for unit, price in (("GBX", "8950"), ("GBP", "89.5")):
        (held,), now = t212_track.live(_account(unit, price))
        assert (held.cost, now[held.isin]) == (Decimal("89.5"), Decimal("89.5"))
    with pytest.raises(ValueError, match="TSTl_EQ: a price in 'USD' is not read"):
        t212_track.live(_account("USD", "89.5"))
    gone = ("holdings", "state", "told", "main")
    assert [name for name in gone if hasattr(t212_track, name)] == []
    code = Path(t212_track.__file__).read_text(encoding="utf-8")
    assert len(code.splitlines()) <= 178
