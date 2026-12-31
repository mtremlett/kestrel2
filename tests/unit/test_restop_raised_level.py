"""A stop the desk's round raised sells at the level it was raised to, and the sale is booked
(STP-03): a price that rises, dips above the stop, then falls through it."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_reports import IITU
from test_running import FLAT_, MON, VOLUME, _desk

from desk import bar_rounds, book, day, rounds, running
from desk.broker import Pretend
from desk.orders import Order, Settings
from desk.store import Bar

BUY = "20261113-ema_9_21-IITU"  #: a desk buy whose stop trails and which sells in thirds
FIRST = Decimal(36)  #: the stop it was bought with, ten percent under its 40
#: three quarters of the open gain held (restop.LOCKS): of the 5 made by a close of 45, then of 6
RAISED, AGAIN = Decimal("43.75"), Decimal("44.5")
TUE, WED = MON + timedelta(days=1), MON + timedelta(days=2)


def _bar(on: Bar, opened: str, high: str, low: str, close: str) -> Bar:
    return Bar(on.day, Decimal(opened), Decimal(high), Decimal(low), Decimal(close), VOLUME)


@pytest.mark.parametrize(
    ("opened", "sold_at"), [("45", AGAIN), ("42", Decimal(42))], ids=["through it", "open below"]
)
def test_a_raised_stop_sells_at_the_level_it_was_raised_to_and_the_sale_is_booked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, opened: str, sold_at: Decimal
) -> None:
    """Nine bought at 40 under a stop at 36. Monday's round raises it on a close of 45 (and sells
    a third), Tuesday's on one of 46; a dip to 44.60 leaves it, and Wednesday's round, on a close
    of 45, never lowers it. The fall to 30 then sells the six left at the raised level, or at the
    open when the day opens under it, and the desk's step books it once."""
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    for module in (rounds, bar_rounds, running):
        monkeypatch.setattr(module, "TRADED", (IITU,))
    days = [Bar(at.date(), *(Decimal(40),) * 4, VOLUME) for at in (MON, TUE, WED)]
    bars = (
        *FLAT_[:-1],
        _bar(FLAT_[-1], "45", "45", "45", "45"),
        _bar(days[0], "45", "46", "45", "46"),
        _bar(days[1], "46", "46", "44.6", "45"),
        _bar(days[2], opened, opened, "30", "30"),
    )
    broker, bought = Pretend({IITU: bars}, {}), FLAT_[-3].day
    for on in (bought, *(b.day for b in days)):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    broker.open(bought)
    buy = Order(BUY, IITU, 9, Decimal(40), Decimal(1), FIRST, session=bought)
    assert book.send(tmp_path, broker, buy, Settings(Decimal(4750))).filled == 9
    rested = []
    for now, seen in ((MON, bars[:-3]), (TUE, bars[:-2]), (WED, bars[:-1])):
        if now != WED:  #: Wednesday's market opens after its round
            broker.open(now.date())
        rounds._round(_desk(tmp_path, IITU=seen)[0], broker, "LSE", now)  # type: ignore[arg-type]
        rested.append(broker.resting_stops())
    assert rested == [{"IITU": (6, RAISED)}, {"IITU": (6, AGAIN)}, {"IITU": (6, AGAIN)}]
    assert book.levels(tmp_path)[f"{BUY}-stop"] == AGAIN, "the desk kept another level"
    broker.open(WED.date())
    desk = _desk(tmp_path, IITU=bars[:-1])[0]
    for _ in range(2):
        running._collect(desk, broker, WED)  # type: ignore[arg-type]
    sales = [f for f in book.fills(tmp_path) if f.order_id == f"{BUY}-stop"]
    assert [(f.quantity, f.price, f.day) for f in sales] == [(-6, sold_at, WED.date())]
    assert book.positions(tmp_path) == {} and broker.holdings() == () == broker.stops()
    assert book.reconcile(tmp_path, broker) == ()
