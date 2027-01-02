"""With the kill switch on the desk's round leaves every held line's stop where it rests: not
moved, not taken off, still selling at the broker. Released, the next round raises it (EMG-06)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_reports import IITU
from test_running import FLAT_, MON, VOLUME, _desk

from desk import bar_rounds, book, day, kill, restop, rounds
from desk.broker import Pretend
from desk.orders import Order, Settings
from desk.store import Bar

#: a desk buy under a rule outside the five: its stop trails and it sells in thirds
BUY = "20261113-ema_9_21-IITU"
FIRST = Decimal(36)  #: the stop it was bought with, ten percent under its 40
TUE = MON + timedelta(days=1)


def _bar(price: int, low: int, on: Bar | None = None) -> Bar:
    at = on.day if on else TUE.date()
    return Bar(at, Decimal(price), Decimal(price), Decimal(low), Decimal(price), VOLUME)


def _held(patch: pytest.MonkeyPatch, root: Path) -> tuple[Pretend, tuple[Bar, ...]]:
    """Nine IITU bought at 40 under a stop at 36 that then closed at 45, so a round owes them a
    higher stop and the sale of a third; and a Tuesday that falls through the stop."""
    patch.setattr(day, "trade", lambda *_, **__: ())
    for module in (rounds, bar_rounds):
        patch.setattr(module, "TRADED", (IITU,))
    bars = (*FLAT_[:-1], _bar(45, 45, FLAT_[-1]))
    monday = Bar(MON.date(), *(Decimal(45),) * 4, VOLUME)
    broker, bought = Pretend({IITU: (*bars, monday, _bar(45, 30))}, {}), bars[-3].day
    for on in (bought, MON.date()):
        book.record_rates(root, on, {"GBP": Decimal(1)})
    broker.open(bought)
    buy = Order(BUY, IITU, 9, Decimal(40), Decimal(1), FIRST, session=bought)
    book.send(root, broker, buy, Settings(Decimal(4750)))
    broker.open(MON.date())
    return broker, bars


def test_with_the_kill_switch_on_a_round_leaves_each_stop_resting_and_released_it_is_raised(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker, bars = _held(monkeypatch, tmp_path)
    desk = _desk(tmp_path, IITU=bars)[0]
    kept = book.levels(tmp_path)
    kill.pull(tmp_path, broker, MON, "his word")
    rounds._round(desk, broker, "LSE", MON)  # type: ignore[arg-type]
    asked = restop.move(tmp_path, broker, [IITU], {IITU: bars})  #: the day's own call of it
    assert asked == {}, "a stop's move was sent while the switch was on"
    assert broker.resting_stops() == {"IITU": (9, FIRST)}, "the stop was moved or taken off"
    assert book.positions(tmp_path) == {"IITU": 9}, "a sale went while the switch was on"
    assert book.levels(tmp_path) == kept, "the desk kept a level the broker was never sent"
    kill.release(tmp_path, MON, "his word")
    rounds._round(desk, broker, "LSE", MON)  # type: ignore[arg-type]
    shares, level = broker.resting_stops()["IITU"]
    assert shares == book.positions(tmp_path)["IITU"] == 6, "the third owed was not sold"
    assert level > FIRST, "released, the round did not raise the stop"


def test_a_stop_resting_while_the_kill_switch_is_on_still_sells_and_is_booked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker, bars = _held(monkeypatch, tmp_path)
    kill.pull(tmp_path, broker, MON, "his word")
    rounds._round(_desk(tmp_path, IITU=bars)[0], broker, "LSE", MON)  # type: ignore[arg-type]
    broker.open(TUE.date())
    book.collect(tmp_path, broker)
    assert book.killed(tmp_path) is not None, "the switch came off by itself"
    assert book.positions(tmp_path) == {} and broker.holdings() == (), "the stop did not sell"
    assert book.fills(tmp_path)[-1].price == FIRST
