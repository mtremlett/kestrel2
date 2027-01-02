"""RB-577: the one send hands the gate what the book's five-times funds cost already."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book
from desk.broker import Pretend
from desk.halt import Blocker, Stopped
from desk.lines import TRADED, Line
from desk.orders import Order, Sale, Settings
from desk.risk import Standing
from desk.store import Bar

MON = date(2025, 11, 10)
HELD = next(line for line in TRADED if line.leverage == 5)
NEW, PLAIN = Line("F5", "LSE", "GBP", 5), Line("P", "LSE", "GBP", 1)
ROOM, WIDE = Settings(Decimal(10_000)), Settings(Decimal(40_000))
CALM = Standing(Decimal(0), Decimal(0), 0)
BAR = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 10**6)


def _order(name: str, line: Line, shares: int) -> Order:
    return Order(name, line, shares, Decimal(50), Decimal(1), Decimal(45), session=MON)


def test_the_one_send_refuses_a_five_times_buy_that_takes_them_all_past_five_per_cent(
    tmp_path: Path,
) -> None:
    broker = Pretend({line: (BAR,) for line in (HELD, NEW, PLAIN)}, {})
    broker.open(MON)
    first = _order(f"20251107-inc_up-{HELD.symbol}", HELD, 8)  #: 400 pounds, on another side
    assert book.send(tmp_path, broker, first, WIDE).filled == 8
    with pytest.raises(Stopped, match="5%") as refused:
        book.send(tmp_path, broker, _order("n-0", NEW, 3), ROOM, standing=CALM)
    assert refused.value.blocker is Blocker.GATE
    assert broker.report("n-0") is None, "it reached the broker"
    assert book.send(tmp_path, broker, _order("n-1", NEW, 1), ROOM, standing=CALM).filled == 1
    assert book.send(tmp_path, broker, _order("p-0", PLAIN, 10), ROOM, standing=CALM).filled == 10
    assert book.send(tmp_path, broker, _order("t-0", NEW, 2), ROOM).filled == 2, "an order test's"
    sale = Sale("s-0", NEW, 1, session=MON)
    assert book.send(tmp_path, broker, sale, ROOM, standing=CALM).filled == 1
    with pytest.raises(Stopped, match="F5 is not listed"):  #: its leverage cannot be told
        book.send(tmp_path, broker, _order("h-0", HELD, 1), ROOM, standing=CALM)


def test_a_five_times_buy_still_working_counts_towards_the_five_per_cent(tmp_path: Path) -> None:
    broker = Pretend({line: (BAR,) for line in (HELD, NEW, PLAIN)}, {})
    broker.open(MON)
    broker.halt(NEW.symbol)
    broker.halt(PLAIN.symbol)
    assert book.send(tmp_path, broker, _order("n-0", NEW, 8), WIDE).filled == 0  #: 400 pounds
    assert book.send(tmp_path, broker, _order("p-0", PLAIN, 10), ROOM).filled == 0  #: 500, plain
    with pytest.raises(Stopped, match="5%"):
        book.send(tmp_path, broker, _order("h-0", HELD, 3), ROOM, standing=CALM)
    assert book.send(tmp_path, broker, _order("h-1", HELD, 1), ROOM, standing=CALM).filled == 1
