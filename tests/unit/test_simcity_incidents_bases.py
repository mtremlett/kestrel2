"""SimCity's hourly-message promise: the report is handed the day figure the promise builds."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from desk import pnl, simcity_incidents
from desk.lines import LINES
from desk.orders import Leg, charges

if TYPE_CHECKING:
    import pytest


def test_the_bases_promise_hands_the_hourly_report_its_own_day_figure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ten VUAG held up £1 from Friday's close and one EQQQ bought at 310 now 312: the day is
    £12 less the one cost model's charge on the buy, and the report is told it, never left to
    sum the day a second way."""
    handed: list[object] = []
    report = pnl.report

    def heard(*args: object, **kwargs: object) -> str:
        handed.append(kwargs.get("own"))
        return report(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(pnl, "report", heard)
    eqqq = next(x for x in LINES if x.symbol == "EQQQ")
    buy = charges(eqqq, Leg.BUY, 1, Decimal(310), Decimal(1)).total
    assert simcity_incidents._bases()
    assert handed == [Decimal(12) - buy]
