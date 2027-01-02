"""book: the most lines the one send lets a broker hold, twenty on paper and real money's five."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from desk import book, paper, placing
from desk.broker import Pretend
from desk.halt import Stopped
from desk.lines import Line
from desk.orders import Order, Settings
from desk.store import Bar


def test_the_one_send_buys_a_sixth_line_on_paper_and_refuses_it_at_any_other_broker(
    tmp_path: Path,
) -> None:
    whole = Settings(Decimal(10_000), new_lines=9, open_risk=Decimal(1), correlation=Decimal(2))
    lines, on = [Line(s, "LSE", "GBP", 1) for s in "ABCDEF"], date(2025, 11, 10)
    bar = Bar(on, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 10**6)
    pretend = Pretend({line: (bar,) for line in lines}, {})
    pretend.open(on)
    real = Mock(wraps=pretend)  #: answers as the pretend broker, and is not one
    book.record_rates(tmp_path, on, {"GBP": Decimal(1)})

    def buy(n: int, at: Any, room: Settings) -> int:
        order = Order(f"o-{n}", lines[n], 10, Decimal(50), Decimal(1), Decimal(45))
        return book.send(tmp_path, at, order, room).filled

    assert [buy(n, real, whole) for n in range(3)] == [10] * 3
    with pytest.raises(Stopped, match="3 holdings already, at most 3"):  #: a tighter room stays
        buy(3, real, replace(whole, lines=3))
    assert [buy(n, real, whole) for n in (3, 4)] == [10] * 2
    with pytest.raises(Stopped, match="5 holdings already, at most 5"):
        buy(5, real, whole)
    assert buy(5, pretend, whole) == 10, "paper's sixth line refused"
    account = placing.Paper({}, tmp_path, lambda: datetime.now(UTC), paper.Door(paper.DESK))
    assert book._lines_held(account, whole) == whole, "the paper account held to real money's five"
