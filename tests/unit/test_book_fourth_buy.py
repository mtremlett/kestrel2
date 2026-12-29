"""The one send hands the gate the day's own fills, so a line's fourth buy in a day is refused."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, conformance_parts
from desk.broker import Pretend
from desk.conformance_tape import RUNS_HOME
from desk.halt import Blocker, Stopped
from desk.lines import Line
from desk.orders import Order, Sale, Settings
from desk.store import Bar

A, B = Line("A", "LSE", "GBP", 1), Line("B", "LSE", "GBP", 1)
MON, TUE = date(2025, 11, 10), date(2025, 11, 11)
ROOM = Settings(Decimal(10_000))


def _bar(day: date) -> Bar:
    return Bar(day, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 10**7)


def test_the_one_send_refuses_a_lines_fourth_buy_of_the_day_from_the_books_own_fills(
    tmp_path: Path,
) -> None:
    broker = Pretend({x: (_bar(MON), _bar(TUE)) for x in (A, B)}, {})
    broker.open(MON)

    def send(name: str, line: Line, day: date, sells: bool = False) -> book.Sent:
        at = datetime(day.year, day.month, day.day, 9, tzinfo=UTC)
        buy = Order(name, line, 1, Decimal(50), Decimal(1), Decimal(45))
        try:
            return book.send(tmp_path, broker, Sale(name, line, 1) if sells else buy, ROOM, now=at)
        except Stopped as stopped:
            return book.Sent(name, 0, str(stopped), stopped.blocker)

    for n in (1, 2, 3):
        assert send(f"buy-{n}", A, MON).filled == 1, "each of the day's first three buys goes"
    fourth = send("buy-4", A, MON)
    assert (fourth.filled, fourth.blocker) == (0, Blocker.GATE), f"a fourth buy went: {fourth}"
    assert "at most 3 buys a line a day" in str(fourth.reason), fourth.reason
    assert "buy-4" not in broker.submitted(), "a refused buy reached the broker"
    assert send("other", B, MON).filled == 1, "another line is bought as before"
    assert send("sale", A, MON, sells=True).filled == 1, "a sale is never held by it"
    broker.open(TUE)
    assert send("buy-5", A, TUE).filled == 1, "the next day the line may be bought again"


def test_a_second_conformance_run_of_a_day_draws_no_line_its_book_bought_that_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broker = Pretend({A: (_bar(MON),)}, {})
    broker.open(MON)
    buy = Order("conf1", A, 1, Decimal(50), Decimal(1), Decimal(45))
    book.send(tmp_path / RUNS_HOME, broker, buy, ROOM, now=datetime(2025, 11, 10, 9, tzinfo=UTC))
    offered: list[list[Line]] = []

    def found(lines: list[Line], *_: object) -> None:
        offered.append(list(lines))
        raise LookupError

    monkeypatch.setattr(conformance_parts, "_found", found)
    for day in (MON, TUE):
        with pytest.raises(LookupError):
            conformance_parts.plan([A, B], A, day, {}, "0900", tmp_path)
    assert offered == [[B], [A, B]], offered
