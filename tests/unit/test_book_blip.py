"""book.send: a gateway blip reading the fills after the place must not hide a stop's gap."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, halt
from desk.broker import Disconnected, Fill, Pretend
from desk.halt import Stopped
from desk.lines import Line
from desk.orders import Order, Settings
from desk.store import Bar

A, B = Line("A", "LSE", "GBP", 1), Line("B", "LSE", "GBP", 1)
MON, TUE = date(2025, 11, 10), date(2025, 11, 11)


def _bar(day: date, low: int) -> Bar:
    return Bar(day, Decimal(50), Decimal(51), Decimal(low), Decimal(51), 1)


class _GapAndBlip(Pretend):
    blip = True

    def fills(self) -> tuple[Fill, ...]:
        """The gateway's 2110 after the place, and a stop sold far under its buy's price."""
        if self.blip and self.submitted():
            self.blip = False
            raise Disconnected("the gateway says 2110")
        told = super().fills()
        return (*told, Fill("9.9.01", "o-1-stop", "A", -3, Decimal(20), TUE)) if told else told


def test_a_gap_unjudged_by_a_blip_after_the_place_is_judged_by_the_next_send_of_any_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(book, "TRADED", (A, B))
    bars = (_bar(MON, 49), _bar(TUE, 44))
    broker = _GapAndBlip({A: bars, B: bars}, {})
    broker.open(TUE)
    book.record_rates(tmp_path, TUE, {"GBP": Decimal(1)})
    settings = Settings(Decimal(1000))  #: limit 5% = 50; lost 90
    order = Order("o-1", A, 3, *map(Decimal, (50, 1, 45)))
    assert "2110" in str(book.send(tmp_path, broker, order, settings).reason)
    assert not halt.in_force(tmp_path)
    with pytest.raises(Stopped):
        book.send(tmp_path, broker, Order("o-2", B, 3, *map(Decimal, (50, 1, 45))), settings)
    assert halt.in_force(tmp_path)
