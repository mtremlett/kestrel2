"""restop: the stop is set from the fill (R-RUNNER-220): a buy sized on the signal close leaves
its stop there, and the next step moves it to 10% under the fill's own price, once."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, day, restop, venues
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Order, Settings
from desk.store import Bar

DAYS = venues.sessions("LSE", date(2025, 1, 6), date(2025, 2, 28))[:23]
LINE = Line("A", "LSE", "GBP", 1)
ROOM, POUNDS = Settings(Decimal(10_000)), {"GBP": Decimal(1)}


def _bars(open_: str) -> tuple[Bar, ...]:
    """Twenty flat days, a close of 9 that Bollinger buys, then a morning opening at open_."""
    flat = [Bar(on, *(Decimal(10),) * 4, 10**7) for on in DAYS[:20]]
    signal = Bar(DAYS[20], *(Decimal(9),) * 4, 10**7)
    opened = Decimal(open_)
    return (
        *flat,
        signal,
        Bar(DAYS[21], opened, opened + 1, opened - Decimal("0.2"), opened, 10**7),
    )


@pytest.mark.parametrize(
    ("open_", "first", "due"), [("8.5", "8.1", "7.65"), ("9.5", "8.1", "8.55"), ("9", "8.1", None)]
)
def test_a_fills_stop_rests_ten_percent_under_the_fill_and_is_moved_once(
    tmp_path: Path, open_: str, first: str, due: str | None
) -> None:
    bars = _bars(open_)
    broker = Pretend({LINE: bars}, {})
    broker.open(DAYS[21])
    before = {LINE: bars[:21]}
    day.trade(tmp_path, before, broker, ROOM, DAYS[21], POUNDS)
    restop.move(tmp_path, broker, before)
    level = Decimal(due or first)
    assert broker.resting_stops()["A"][1] == level and book.positions(tmp_path)["A"] > 0
    assert list(book.levels(tmp_path).values()) == [level], "the level is kept as it was set"
    sends = []
    broker.restop = lambda *a: sends.append(a)  # type: ignore[method-assign]
    restop.move(tmp_path, broker, before)  #: the step run again
    assert sends == [], "a stop already under its fill is not moved again"


def test_a_thin_line_is_bought_to_one_percent_of_its_traded_pounds(tmp_path: Path) -> None:
    """SIZ-10 through the day: bars trading 100 shares a day cap the buy at 1% of ~20,000 pounds."""
    thin = tuple(Bar(b.day, b.open, b.high, b.low, b.close, 100) for b in _bars("8.5"))
    broker = Pretend({LINE: thin}, {})
    broker.open(DAYS[21])
    day.trade(tmp_path, {LINE: thin[:21]}, broker, ROOM, DAYS[21], POUNDS)
    assert 0 < book.positions(tmp_path)["A"] * 9 <= Decimal("0.01") * 20_000


def test_a_stops_row_for_a_line_sold_to_nothing_is_history_and_never_sent(tmp_path: Path) -> None:
    """R-RUNNER-512: stops.csv is a history of levels by buy, not a register of live stops; a
    row whose line the broker holds at 0 is never placed or moved (a stop on nothing is a short)."""
    (tmp_path / book.STOPS).write_text("stop,level\n1-stop,8.1\n", encoding="utf-8")
    broker = Pretend({LINE: _bars("8.5")}, {})
    sends: list[object] = []
    broker.restop = lambda *a: sends.append(a)  # type: ignore[method-assign]
    assert restop.move(tmp_path, broker, [LINE]) == {} and sends == []
    assert broker.resting_stops() == {}, "no stop was rested on a line held at 0"
    assert book.levels(tmp_path) == {"1-stop": Decimal("8.1")}, "the history is left as it was"


@pytest.mark.parametrize("desks", [False, True])
def test_each_stop_is_moved_on_its_own_buyers_side(tmp_path: Path, desks: bool) -> None:
    """A line the zoo alone holds is restopped on the zoo's side; with the desk's shares beside
    it, each side's stop moves apart and the desk's is never set from the zoo's fill."""
    broker = Pretend({LINE: _bars("8.5")}, {})
    broker.open(DAYS[21])
    buys = [("20250131-zoo_x-A", 1)] + ([("20250131-s-A", 10)] if desks else [])
    for order_id, shares in buys:
        order = Order(order_id, LINE, shares, Decimal(9), Decimal(1), Decimal("8.1"))
        book.send(tmp_path, broker, order, ROOM)
    moved = restop.move(tmp_path, broker, {LINE: _bars("8.5")[:21]})
    assert moved == {"A": Decimal("7.65")}
    assert ("A" in broker.resting_stops()) == desks
    assert broker.resting_stops(zoo=True) == {"A": (1, Decimal("7.65"))}
