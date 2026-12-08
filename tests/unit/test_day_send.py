"""The day's one send: the round's one cap counts the orders that asked the broker."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, day_send, paper
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import LINES
from desk.orders import Order, Settings
from desk.store import Bar


def test_one_order_answered_twice_in_a_round_spends_one_slot_of_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The zoo's yield sale and its rule's own sell carry one id; the second answer is the old
    fill, so a round of 2 slots holding that id twice still sends; two ids, or one id refused at
    the broker twice (each a real ask), carry the next."""
    line, mon = LINES[0], date(2025, 11, 10)
    five = Decimal(5)
    bar = Bar(mon, five, five, five, five, 10**7)
    monkeypatch.setattr(paper, "MAX_ORDERS", 2)
    once, other = book.Sent("z-zoo_in-A", 1, None), book.Sent("z-desk_in-B", 1, None)
    no = book.Sent("z-zoo_in-A", 0, "refused", Blocker.BROKER)
    rounds = (((once, once), None), ((once, other), Blocker.CARRIED), ((no, no), Blocker.CARRIED))
    for n, (round_, blocker) in enumerate(rounds):
        broker = Pretend({line: (bar,)}, {})
        broker.open(mon)
        order = Order(f"20251110-desk_in-{line.symbol}", line, 1, *map(Decimal, (5, 1, 4)))
        sent = day_send._send(
            tmp_path / str(n), broker, order, Settings(Decimal(10_000)), None, None, round_=round_
        )
        assert sent.blocker is blocker and len(broker.submitted()) == (blocker is None)
