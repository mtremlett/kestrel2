"""expected: each paper day lived again at the pretend broker, from the ledger's holdings before
it, gives the profit the engine expected; the real day's fills are what it is judged against."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_day import DAYS, FIVE, MARKET
from test_orders import FIXED, at_fees

from desk import day, expected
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
    The next day opens holding them, whose stops as they rested then the desk does not keep: it
    is refused, named, never lived under a later stop. The real folder is left byte for byte."""
    real, root = Slipped(MARKET, {}), tmp_path / "desk"
    records = []
    for on in DAYS[20:23]:
        real.open(on)
        records.append(day.run(root, MARKET, real, FIVE, on, GBP))
    files = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    first = expected.lived(root, MARKET, FIVE, DAYS[21], GBP)
    bought = sum(f.quantity for f in real.fills() if f.quantity > 0)
    slip = SLIP * bought + records[1].costs.total - first.costs.total  #: 110.50 and 0.24
    assert (bought, first.profit, records[1].profit) == (1105, *map(Decimal, ("-39.80", "-150.54")))
    assert first.profit and records[1].profit and first.profit - records[1].profit == slip
    with pytest.raises(NotImplementedError, match=r"opens holding \['A', 'B', 'C', 'D', 'H'\]"):
        expected.lived(root, MARKET, FIVE, DAYS[22], GBP)
    assert {path: path.read_bytes() for path in root.rglob("*") if path.is_file()} == files
