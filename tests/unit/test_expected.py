"""expected: each paper day lived again at the pretend broker, from the ledger's holdings before
it, gives the profit the engine expected; the real day's fills are what it is judged against."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

import pytest
from test_day import DAYS, FIVE, MARKET
from test_orders import FIXED, at_fees

from desk import book, day, expected, halt
from desk.broker import Fill, Pretend
from desk.orders_parts import HALF_SPREAD, SLIPPAGE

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
    """Five lines bought at the open of 10.5 (H at 9), each a dime dear, each real day run on
    the bars up to its end: lived from bars that run past it, the engine expected the record's
    profit and the slip on every share, and what the dear fills added to the costs. Refused,
    named, the next day, opening holding them (their stops as they rested then not kept), and a
    day with a halt or the kill switch on in it. The real folder is left byte for byte."""
    real, root = Slipped(MARKET, {}), tmp_path / "desk"
    records = []
    for on in DAYS[20:23]:
        real.open(on)
        known = {line: tuple(b for b in bars if b.day <= on) for line, bars in MARKET.items()}
        records.append(day.run(root, known, real, FIVE, on, GBP))
    files = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    first = expected.lived(root, MARKET, FIVE, DAYS[21], GBP)
    bought = sum(f.quantity for f in real.fills() if f.quantity > 0)
    #: the dearer fills' slip (981 x 0.1 = 98.10) and the spread and slippage they cost (0.2158)
    slip = SLIP * bought * (1 + HALF_SPREAD + SLIPPAGE)
    assert (bought, first.profit, records[1].profit) == (981, *map(Decimal, ("-36.93", "-135.25")))
    assert first.profit is not None and records[1].profit is not None
    assert first.profit - records[1].profit == slip.quantize(Decimal("0.01")) == Decimal("98.32")
    assert {path: path.read_bytes() for path in root.rglob("*") if path.is_file()} == files
    with pytest.raises(NotImplementedError, match=r"opens holding \['A', 'B', 'C', 'D', 'H'\]"):
        expected.lived(root, MARKET, FIVE, DAYS[22], GBP)
    evening = datetime.combine(DAYS[20], time(20), UTC)
    halt.lift(root, halt.call(root, evening, "a drill"), evening, "drilled")
    with pytest.raises(NotImplementedError, match="a halt in force, called"):
        expected.lived(root, MARKET, FIVE, DAYS[20], GBP)
    book.turn(root, book.Switch.ON, evening, "a drill")
    with pytest.raises(NotImplementedError, match="the kill switch on"):
        expected.lived(root, MARKET, FIVE, DAYS[21], GBP)
