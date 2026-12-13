"""book.collect: a stop sold past the gap loss halts buying, from every caller."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from functools import partial
from pathlib import Path

import pytest

from desk import book, day, halt
from desk.broker import Broker, Fill
from desk.lines import Line
from desk.orders import Settings

SIX = tuple(Line(symbol, "LSE", "GBP", 1) for symbol in "ABCDEF")
MON, TUE = date(2025, 11, 10), date(2025, 11, 11)


class _Gapped:
    def __init__(self, *told: Fill) -> None:
        self.told = told

    def fills(self) -> tuple[Fill, ...]:
        return self.told

    def cancel(self) -> tuple[str, ...]:
        return ()


def _into(told: list[str], *words: str) -> None:
    told.extend(words)


def _stood_down(root: Path, stub: Broker, tell: Callable[..., None]) -> None:
    day._stand_down(root, {line: () for line in SIX}, stub, Settings(Decimal(1000)), tell)


@pytest.mark.parametrize("caller", ["collect", "stand_down"])
@pytest.mark.parametrize(("price", "stands_down"), [(45, False), (44, True)])
def test_collect_halts_buying_on_a_stop_sold_past_gap_loss_from_every_caller(
    tmp_path: Path, caller: str, price: int, stands_down: bool
) -> None:
    buy = Fill("1.1.01", "o-1", "A", 10, Decimal(50), MON)
    sale = Fill("2.1.01", "o-1-stop", "A", -10, Decimal(price), TUE)  #: limit 5% of 1,000 = 50
    told: list[str] = []
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    stub: Broker = _Gapped(buy, sale)  # type: ignore[assignment]  # a stub broker
    tell = partial(_into, told)
    if caller == "collect":
        book.collect(tmp_path, stub, SIX, Settings(Decimal(1000)), tell)
    else:
        _stood_down(tmp_path, stub, tell)
    assert bool(halt.in_force(tmp_path)) is stands_down and bool(told) is stands_down
