"""expected: each paper day lived again at the pretend broker, from the ledger's holdings before
it, gives the profit the engine expected; the real day's fills are what it is judged against."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_day import DAYS, FIVE, MARKET
from test_orders import FIXED, at_fees

from desk import book, day, expected
from desk.broker import Fill, Pretend

SLIP = Decimal("0.1")  #: what each share bought paid over the open the engine fills at
GBP = {"GBP": Decimal(1)}


@pytest.fixture(autouse=True)
def fixed_fees(monkeypatch: pytest.MonkeyPatch) -> None:
    """The day's figures at IBKR's fixed London plan, as test_day's."""
    at_fees(monkeypatch, FIXED)


class Slipped(Pretend):
    """The paper broker as it was that day: every buy filled a dime above the open."""

    def _fill(self, order_id: str, symbol: str, quantity: int, price: Decimal, on: date) -> Fill:
        return super()._fill(order_id, symbol, quantity, price + SLIP * (quantity > 0), on)


def test_a_day_whose_buy_filled_above_the_close_expects_more_than_its_record_by_the_slip(
    tmp_path: Path,
) -> None:
    """Five lines bought at the open of 10.5 (H at 9), each a dime dear: the engine expected the
    record's profit and the slip on every share, and what the dear fills added to the costs.
    The next day is lived from the ledger's holdings before it: all five sold, the book the
    pretend broker's; and the real folder is left as it was."""
    real, root = Slipped(MARKET, {}), tmp_path / "desk"
    records = []
    for on in DAYS[21:23]:
        real.open(on)
        records.append(day.run(root, MARKET, real, FIVE, on, GBP))
    first, second = (expected.lived(root, MARKET, FIVE, on, GBP) for on in DAYS[21:23])
    bought = sum(f.quantity for f in real.fills() if f.quantity > 0)
    slip = SLIP * bought + records[0].costs.total - first.costs.total  #: 110.50 and 0.24
    assert (bought, first.profit, records[0].profit) == (1105, *map(Decimal, ("-39.80", "-150.54")))
    assert first.profit and records[0].profit and first.profit - records[0].profit == slip
    assert (second.day, second.counted, second.mismatches) == (DAYS[22], 10, ()), second
    kept = tuple(r.day for r in day.records(root)), len(book.fills(root))
    assert kept == (DAYS[21:23], 10), "the real folder written to"
