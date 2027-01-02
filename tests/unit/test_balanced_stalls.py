"""Each way a paper order stalls, lived on the four-line holding's own two orders: its first
day's buy and its month-end re-set's sale. Whatever the broker does, the book ends as the
broker's, each share is under a stop, and no order goes twice (RB-903's ways, NORTH_STAR G3)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_balanced import FOUR, RATES, ROOM
from test_balanced_first_day import EVE, FIRST, LINE, NEXT, _begun, _round

from desk import balanced, book, halt
from desk.broker import Crash, Fault, Pretend
from desk.halt import Blocker
from desk.orders import Order, Settings, stop_under
from desk.running_notes import Desk

LATE, CUT = "filled late", "filled, then the link broke"  #: the broker's ways that are no Fault
DIES = (Fault.CRASH, Fault.STRAND, Fault.RESTART)  #: the desk itself dies in the send


def _stalls(broker: Pretend, symbol: str, way: Fault | str) -> None:
    """The line's next order alone stalls, in that way."""
    broker._faults.clear()
    if isinstance(way, Fault):
        broker._faults[symbol] = way
    else:
        (broker._lagging if way == LATE else broker._breaks).add(symbol)


def _day(desk: Desk, broker: Pretend, on: date, dies: bool = False) -> dict[str, int]:
    """Three passes of London's round that day, after the one the desk dies in where it does;
    the book is the broker's at the morning's check and after each pass, every share stopped."""
    broker.open(on)
    assert book.reckon(desk.root, broker, on)[1] == (), "the morning's check"
    if dies:
        with pytest.raises(Crash):
            _round(desk, broker, on)
    for _ in range(3):
        _round(desk, broker, on)
        held = book.positions(desk.root)
        assert held == dict(broker.holdings()) == dict(broker.stops())
    return held


def _named(root: Path, symbol: str) -> bool:
    """Whether the first day's list names the line's order under the broker."""
    listed = halt.morning(root, FIRST)[Blocker.BROKER]
    return f"{EVE:%Y%m%d}-balanced-{symbol}" in {b.order_id for b in listed}


@pytest.mark.parametrize(
    ("way", "first_day", "named"),
    [
        (Fault.REJECT, False, True),
        (Fault.DISCONNECT, True, False),
        (Fault.CRASH, True, False),
        (Fault.STRAND, True, False),
        (Fault.RESTART, True, False),
        (CUT, True, True),
        (LATE, False, True),
    ],
)
def test_a_stalled_first_buy_ends_bought_once_and_whole_by_the_next_morning(
    tmp_path: Path, way: Fault | str, first_day: bool, named: bool
) -> None:
    desk, broker = _begun(tmp_path / "desk", False)
    aims = balanced._aims(desk.root, desk.held(FIRST)[0], RATES, (FIRST, EVE), ROOM, {})
    assert isinstance(aims, dict), aims
    _stalls(broker, "CMOD", way)
    held = _day(desk, broker, FIRST, way in DIES)
    assert set(held) == {*FOUR} - (set() if first_day else {"CMOD"}), "the other three are bought"
    assert _named(desk.root, "CMOD") is named, "a buy not done, or not answered, is on the list"
    after = _day(desk, broker, NEXT)
    assert all(0 <= aims[s][0] - after[s] <= 1 for s in FOUR), (aims, after)


def test_a_first_buy_whose_stop_the_broker_refuses_is_named_by_the_next_mornings_check(
    tmp_path: Path,
) -> None:
    desk, broker = _begun(tmp_path / "desk", False)
    broker._faults.clear()
    broker._refused.add("CMOD")
    broker.open(FIRST)
    _round(desk, broker, FIRST)
    held = book.positions(desk.root)
    assert dict(broker.stops()) == {s: n for s, n in held.items() if s != "CMOD"}
    broker.open(NEXT)
    assert book.reckon(desk.root, broker, NEXT)[1] == ("CMOD",)
    broker.put_stop_back("CMOD", book.levels(desk.root)[f"{EVE:%Y%m%d}-balanced-CMOD-stop"])
    assert _round(desk, broker, NEXT) == () and dict(broker.stops()) == held, "bought once"
    assert book.reckon(desk.root, broker, NEXT)[1] == ()


@pytest.mark.parametrize(
    ("way", "left"),
    [
        (Fault.REJECT, Decimal(1)),
        (Fault.PARTIAL, Decimal("0.5")),
        (Fault.DISCONNECT, Decimal(0)),
        (Fault.CRASH, Decimal(0)),
        (Fault.STRAND, Decimal(0)),
        (Fault.RESTART, Decimal(0)),
        (CUT, Decimal(0)),
        (LATE, Decimal(0)),
    ],
)
def test_a_stalled_month_end_sale_sells_no_share_twice_and_the_four_never_pass_the_pot(
    tmp_path: Path, way: Fault | str, left: Decimal
) -> None:
    """VUAG a third over its aim and SGLN a fifth under: the sale stalls, the buys go on."""
    desk, broker = _begun(tmp_path / "desk", False)
    saved = desk.held(FIRST)[0]
    aims = balanced._aims(desk.root, saved, RATES, (FIRST, EVE), ROOM, {}, every=True)
    assert isinstance(aims, dict), aims
    broker._faults.clear()
    for symbol, part in (("VUAG", "1.3"), ("SGLN", "0.8")):
        line, shares = LINE[symbol], int(aims[symbol][0] * Decimal(part))
        at, fx = saved[line][-1].close, RATES[line.currency]
        name = f"20261230-balanced-{symbol}"
        order = Order(name, line, shares, at, fx, stop_under(line, at), session=EVE)
        assert book.send(desk.root, broker, order, Settings(ROOM.capital * 20)).filled == shares
    over = book.positions(desk.root)["VUAG"] - aims["VUAG"][0]
    _stalls(broker, "VUAG", way)
    worth = {s: saved[LINE[s]][-1].close * RATES[LINE[s].currency] for s in FOUR}
    held = dict[str, int]()
    for on in (FIRST, NEXT):
        held = _day(desk, broker, on, on == FIRST and way in DIES)
        pounds = sum((n * worth[s] for s, n in held.items()), Decimal(0))
        assert set(held) == set(FOUR) and pounds <= sum(p for _, p in aims.values()), (on, held)
    assert held["VUAG"] - aims["VUAG"][0] == int(over * left), "sold once, no more than the excess"
    assert _named(desk.root, "VUAG") is (way in (Fault.REJECT, Fault.PARTIAL, CUT, LATE))
