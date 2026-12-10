"""expected: a paper day lived again at the pretend broker gives the profit the engine expected."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_day import DAYS, FIVE, MARKET
from test_orders import FIXED, at_fees

from desk import book, day, expected
from desk.broker import Fill, Pretend

SLIP = Decimal("0.10")


class Slipping(Pretend):
    """A broker whose buys fill a little above the bars: the real one's slip."""

    def _fill(self, order_id: str, symbol: str, quantity: int, price: Decimal, on: date) -> Fill:
        return super()._fill(order_id, symbol, quantity, price + (SLIP if quantity > 0 else 0), on)


def test_a_day_whose_buy_filled_above_the_close_expects_more_than_its_record_by_the_slip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Five lines are bought on the day, each filled SLIP above the bars: the day expected at
    the pretend's own fills is better than its record by that slip times the shares bought
    (and the costs of the dearer fills, a hundredth of it)."""
    at_fees(monkeypatch, FIXED)
    on, rates = DAYS[21], {"GBP": Decimal(1)}
    real = Slipping(MARKET, {})
    real.open(on)
    record = day.run(tmp_path / "desk", MARKET, real, FIVE, on, rates)
    bought = sum(f.quantity for f in book.fills(tmp_path / "desk") if f.quantity > 0)
    assert record.profit is not None and bought == 5 * 221
    gained = expected.expected(tmp_path / "desk", MARKET, FIVE, on, rates)
    assert gained is not None
    #: the slip is also charged its own spread and slippage, a hundredth of it at most
    assert SLIP * bought <= gained - record.profit <= SLIP * bought * Decimal("1.01")
