"""RB-1142: the one send counts a line's buys of the day for the desk's own rounds."""

from __future__ import annotations

from datetime import date, datetime, tzinfo
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book
from desk.broker import Pretend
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


def _buy(root: Path, broker: Pretend, name: str, line: Line, day: date, round_: bool) -> book.Sent:
    """One share bought through the one send, with the book's standing as a round hands it."""
    order = Order(name, line, 1, Decimal(50), Decimal(1), Decimal(45), session=day)
    return book.send(root, broker, order, ROOM, standing=CALM if round_ else None)


def test_the_rounds_fourth_buy_of_a_line_in_a_day_is_refused_and_an_order_tests_is_not(
    tmp_path: Path,
) -> None:
    broker = Pretend({line: (_bar(MON), _bar(TUE)) for line in (A, B)}, {})
    broker.open(MON)
    for n in range(3):
        assert _buy(tmp_path, broker, f"a-{n}", A, MON, round_=True).filled == 1
    with pytest.raises(Stopped, match="3 buys a line a day") as refused:
        _buy(tmp_path, broker, "a-3", A, MON, round_=True)
    assert refused.value.blocker is Blocker.GATE
    assert broker.report("a-3") is None, "the fourth reached the broker"
    assert _buy(tmp_path, broker, "a-2", A, MON, round_=True).filled == 1, "it is there already"
    assert _buy(tmp_path, broker, "b-0", B, MON, round_=True).filled == 1
    sale = Sale("s-0", A, 1, session=MON)
    assert book.send(tmp_path, broker, sale, ROOM, standing=CALM).filled == 1
    assert _buy(tmp_path, broker, "t-0", A, MON, round_=False).filled == 1, "an order test's"
    broker.open(TUE)
    assert _buy(tmp_path, broker, "a-4", A, TUE, round_=True).filled == 1


class _Tuesday(datetime):
    @classmethod
    def now(cls, tz: tzinfo | None = None) -> _Tuesday:
        return cls(2025, 11, 11, 15, tzinfo=tz)


def test_a_daily_rounds_buy_dated_the_session_before_counts_the_day_it_trades(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broker = Pretend({A: (_bar(MON), _bar(TUE))}, {})
    broker.open(MON)
    for n in range(3):
        _buy(tmp_path, broker, f"mon-{n}", A, MON, round_=True)
    monkeypatch.setattr(book, "datetime", _Tuesday)
    broker.open(TUE)
    for n in range(3):  #: dated Monday, filled Tuesday: Monday's three hold none of them
        assert _buy(tmp_path, broker, f"tue-{n}", A, MON, round_=True).filled == 1
    with pytest.raises(Stopped, match="3 buys a line a day"):
        _buy(tmp_path, broker, "tue-3", A, MON, round_=True)
