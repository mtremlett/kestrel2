"""A fill the broker gives in the wrong unit (pence for pounds) is named and stops buying."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from desk import book, halt
from desk.book_parts2 import rest
from desk.broker import Disconnected, Fill, Pretend
from desk.halt import Blocker, Stopped
from desk.lines import Line
from desk.orders import Order, Sale, Settings
from desk.risk import Standing
from desk.store import Bar

MON, TUE = date(2025, 11, 10), date(2025, 11, 11)
A, B = Line("A", "LSE", "GBP", 1), Line("B", "LSE", "GBP", 1)
ROOM, CALM = Settings(Decimal(10_000)), Standing(Decimal(0), Decimal(0), 0)


def _bar(day: date) -> Bar:
    return Bar(day, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 10**6)


class _Mistold(Pretend):
    """The pretend broker, its fills of one order given at `times` their real price."""

    def __init__(self, order_id: str, times: str) -> None:
        super().__init__({line: (_bar(MON), _bar(TUE)) for line in (A, B)}, {})
        self._mistold, self._times = order_id, Decimal(times)

    def fills(self) -> tuple[Fill, ...]:
        return tuple(
            replace(f, price=f.price * self._times) if f.order_id == self._mistold else f
            for f in super().fills()
        )


def _order(name: str, line: Line, day: date) -> Order:
    return Order(name, line, 1, Decimal(50), Decimal(1), Decimal(45), session=day)


def _send(root: Path, broker: Pretend, order: Order | Sale, told: list[str]) -> int:
    def tell(_: str, words: str) -> None:
        told.append(words)

    return book.send(root, broker, order, ROOM, tell, standing=CALM).filled


def _traded(root: Path, broker: Pretend) -> list[str]:
    """One share of A bought on Monday and sold on Tuesday, through the desk's one send."""
    told = list[str]()
    broker.open(MON)
    assert _send(root, broker, _order("a-1", A, MON), told) == 1
    broker.open(TUE)
    assert _send(root, broker, Sale("a-2", A, 1, session=TUE), told) == 1, "a sale still goes"
    return told


def _halts(root: Path, order_id: str, price: str) -> int:
    return sum(order_id in h.why and price in h.why for h in halt.in_force(root))


def _read_first_by_the_books_check(root: Path) -> None:
    """The buy's fill is first read by the book's check against the broker, not by a send."""
    broker, order = _Mistold("a-1", "100"), _order("a-1", A, MON)
    broker.open(MON)
    rest(root, order)
    broker.place(order)
    book.reconcile(root, broker)
    assert _halts(root, "a-1", "5000") == 1, "read by the check, and nothing names it"


def test_a_fill_told_in_the_wrong_unit_is_named_and_no_buy_follows_it(tmp_path: Path) -> None:
    right, broker = tmp_path / "right", _Mistold("a-1", "1")
    assert not _traded(right, broker) and not halt.in_force(right), "a right price was named"
    assert _send(right, broker, _order("b-1", B, TUE), []) == 1

    for order_id, times, price in (
        ("a-1", "100", "5000"),
        ("a-1", "0.01", "0.50"),
        ("a-2", "100", "5000"),
        ("a-2", "0.01", "0.50"),
    ):
        case = f"{order_id} filled at {price}, its order's price 50"
        root, broker = tmp_path / f"{order_id}-{times}", _Mistold(order_id, times)
        told = _traded(root, broker)
        assert _halts(root, order_id, price) == 1, f"{case}: booked, and nothing names it"
        assert any(order_id in words and price in words for words in told), f"{case}: not told"
        with pytest.raises(Stopped) as refused:
            _send(root, broker, _order("b-1", B, TUE), told)
        assert refused.value.blocker is Blocker.HALT, case
        assert len(book.fills(root)) == 2, f"{case}: a fill is missing from the ledger"
        assert not book.reconcile(root, broker), f"{case}: the shares are not the broker's"
        for one in halt.in_force(root):
            halt.lift(root, one, datetime.now(UTC), "the price was looked at")
        book.reconcile(root, broker)
        assert not halt.in_force(root), f"{case}: named again once he had lifted it"
    _read_first_by_the_books_check(tmp_path / "check")


def test_only_a_fills_last_version_is_judged_and_a_lost_broker_hides_none(tmp_path: Path) -> None:
    """A price the broker has corrected is not named; one corrected into the wrong unit is, and
    booked and told though the broker is lost as the buys at work are cancelled."""
    told, wrong = Mock(), Fill("1.01", "a-1", "A", 1, Decimal(5000), MON)
    right = replace(wrong, execution_id="1.02", price=Decimal(50))
    unkept = replace(wrong, execution_id="2.01", order_id="b-1", symbol="B")
    broker = Mock(fills=lambda: (wrong, right, unkept), cancel=Mock(side_effect=Disconnected))
    rest(tmp_path, _order("a-1", A, MON))
    for _ in range(2):
        book.collect(tmp_path, broker, tell=told)
        assert not halt.kept(tmp_path), "a corrected price, or one with no level kept, was named"
    broker.fills = lambda: (wrong, right, replace(wrong, execution_id="1.03"))
    with pytest.raises(Disconnected):
        book.collect(tmp_path, broker, tell=told)
    book.collect(tmp_path, broker, tell=told)
    assert _halts(tmp_path, "a-1", "5000") == 1 == told.call_count
    assert [f.price for f in book.fills(tmp_path) if f.order_id == "a-1"] == [Decimal(5000)]
