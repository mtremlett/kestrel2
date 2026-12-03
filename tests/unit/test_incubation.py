"""An INCUBATE rule trades small and apart: 250 pounds, two open, its own line of the book."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import ClassVar

import pytest

from desk import book, day, incubation, strategy
from desk.broker import Pretend
from desk.lines import YARDSTICK, Line
from desk.orders import Refused, Settings, is_zoo, size
from desk.store import Bar
from desk.strategy import CLOSES, Action, Decision, Declared, Timeframe

MON = date(2025, 11, 10)
LINES = [Line(s, "LSE", "GBP", 1) for s in "ABC"]
BAR = Bar(MON, Decimal(10), Decimal(11), Decimal("9.5"), Decimal(10), 10**6)


def _decision(strategy: str, symbol: str) -> Decision:
    return Decision(strategy, symbol, MON, Action.BUY)


def test_a_buy_is_250_pounds_on_its_own_line_and_a_third_is_refused(tmp_path: Path) -> None:
    broker = Pretend({line: (BAR,) for line in LINES}, {})
    broker.open(MON)
    ten = Decimal(10)
    for line in LINES[:2]:
        order = incubation.buy(tmp_path, _decision("r", line.symbol), line, ten, Decimal(1), None)
        assert order.order_id.endswith(f"-inc_r-{line.symbol}") and order.quantity <= 25
        book.send(tmp_path, broker, order, incubation.SMALL)
    assert set(incubation.held(tmp_path)) == {"A", "B"}
    with pytest.raises(Refused, match="2 open"):
        incubation.buy(tmp_path, _decision("r", "C"), LINES[2], ten, Decimal(1), None)


def test_a_pass_rule_is_untouched() -> None:
    desk = size(
        _decision("rsi", "A"), LINES[0], Decimal(10), Decimal(1), Settings(Decimal(10_000)), {}
    )
    assert not incubation.is_incubating(desk.order_id) and desk.quantity > 25


class _In:
    """Always in the market."""

    declared: ClassVar[Declared] = Declared(Timeframe.DAILY, None, (YARDSTICK,), CLOSES)

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return True


class _Out(_In):
    """Never in the market: what it holds, it sells."""

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return False


def test_an_incubated_rules_fill_lands_on_its_own_book_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Easing 3's desk side (O193): the day trades a rule the ladder calls INCUBATE only when it
    is handed it, at 250 pounds, and buy and sale are booked on the incubation line alone."""
    tue, wed = date(2025, 11, 11), date(2025, 11, 12)
    bars = {YARDSTICK: tuple(replace(BAR, day=d) for d in (MON, tue, wed))}
    broker, rates, room = Pretend(bars, {}), {"GBP": Decimal(1)}, Settings(Decimal(10_000))
    monkeypatch.setattr(strategy, "STRATEGIES", {})  # the desk's own rules decide nothing here

    def upto(on: date) -> dict[Line, tuple[Bar, ...]]:  # the bars saved before the day
        return {YARDSTICK: tuple(bar for bar in bars[YARDSTICK] if bar.day < on)}

    def rule(maker: type[strategy.Rule]) -> tuple[incubation.Incubated, ...]:
        return (incubation.Incubated("r", maker, frozenset({YARDSTICK.symbol})),)

    broker.open(tue)
    assert day.trade(tmp_path, upto(tue), broker, room, tue, rates) == ()
    assert book.positions(tmp_path) == {}  # its switch off: nothing is sent
    (bought,) = day.trade(tmp_path, upto(tue), broker, room, tue, rates, incubating=rule(_In))
    assert (bought.order_id, bought.blocker) == ("20251110-inc_r-VUAG", None)
    held = incubation.held(tmp_path)
    assert held == book.positions(tmp_path) == {"VUAG": bought.filled}
    assert 0 < bought.filled * BAR.close <= incubation.POSITION  # small and fixed, never the desk's
    broker.open(wed)
    (sold,) = day.trade(tmp_path, upto(wed), broker, room, wed, rates, incubating=rule(_Out))
    assert (sold.order_id, sold.filled) == ("20251111-inc_r-VUAG", bought.filled)
    fills = book.fills(tmp_path)
    assert [f.quantity for f in fills] == [bought.filled, -bought.filled]
    assert all(incubation.is_incubating(f.order_id) and not is_zoo(f.order_id) for f in fills)
    assert incubation.held(tmp_path) == book.positions(tmp_path) == {}
