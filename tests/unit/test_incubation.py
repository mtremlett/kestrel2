"""An INCUBATE rule trades small and apart: 250 pounds, two open, its own line of the book."""

from __future__ import annotations

from dataclasses import astuple, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import ClassVar

import pytest

from desk import book, book_parts, day, day_parts, day_send, incubation, strategy
from desk import eponymous_breakouts as breakouts
from desk.broker import Fill, Pretend
from desk.lines import YARDSTICK, Line
from desk.orders import Refused, Sale, Settings, is_zoo, size
from desk.risk import Standing
from desk.store import Bar
from desk.strategy import CLOSES, Action, Decision, Declared, Timeframe

MON = date(2025, 11, 10)
LINES = [Line(s, "LSE", "GBP", 1) for s in "ABCDEFGHIJK"]
BAR = Bar(MON, Decimal(10), Decimal(11), Decimal("9.5"), Decimal(10), 10**6)


def _decision(strategy: str, symbol: str) -> Decision:
    return Decision(strategy, symbol, MON, Action.BUY)


def test_a_buy_is_250_pounds_on_its_own_line_and_an_eleventh_is_refused(tmp_path: Path) -> None:
    broker = Pretend({line: (BAR,) for line in LINES}, {})
    broker.open(MON)
    ten = Decimal(10)
    for line in LINES[: incubation.MOST_OPEN]:
        order = incubation.buy(tmp_path, _decision("r", line.symbol), line, ten, Decimal(1), None)
        assert order.order_id.endswith(f"-inc_r-{line.symbol}") and order.quantity <= 25
        book.send(tmp_path, broker, order, incubation.SMALL)
    assert set(incubation.held(tmp_path)) == set("ABCDEFGHIJ")
    with pytest.raises(Refused, match="10 open"):
        incubation.buy(tmp_path, _decision("r", "K"), LINES[10], ten, Decimal(1), None)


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


def test_an_incubated_holding_stands_apart_from_the_desks_room_loss_and_profit(
    tmp_path: Path,
) -> None:
    """Blind review of #2843: each side counts its own holdings and fills; an incubated buy is on
    no desk side (its profit is no desk side's) and spends none of the desk's loss standing."""
    ids = ("d-rule-1", "d-inc_r-1", "d-zoo_a-1")
    sides = [Fill(f"x{n}", ids[n % 3], s, 1, Decimal(5), MON) for n, s in enumerate("ABC")]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *(astuple(f) for f in sides)])
    held = dict.fromkeys("ABC", 1)
    assert [set(book.side(tmp_path, held, f"d-{n}-Z")) for n in ("rule", "inc_r", "zoo_a")] == [
        {"A"},
        {"B"},
        {"C"},
    ]
    assert book.owners(tmp_path) == {"A": book.Side.DESK, "B": book.Side.INC, "C": book.Side.ZOO}
    assert day_parts.standing(tmp_path, MON).new_lines == 1  # the desk's own buy alone


def test_a_desk_buy_on_a_line_an_incubated_rule_holds_sells_it_out_first(tmp_path: Path) -> None:
    broker = Pretend({line: (BAR, replace(BAR, day=date(2025, 11, 11))) for line in LINES}, {})
    broker.open(MON)
    order = incubation.buy(tmp_path, _decision("r", "A"), LINES[0], Decimal(10), Decimal(1), None)
    book.send(tmp_path, broker, order, incubation.SMALL)
    broker.open(date(2025, 11, 11))
    sold = list[book.Sent]()
    tue = date(2025, 11, 11)
    wanted = [replace(_decision("rsi", "A"), day=tue)]
    day._yields(
        tmp_path, broker, Settings(Decimal(10_000)), (MON, None), wanted, {LINES[0]: (BAR,)}, sold
    )
    assert [s.order_id for s in sold] == ["20251111-inc_r-A"] and book.positions(tmp_path) == {}
    assert day_send.sold_refusal(tmp_path, "n", "A", tue, ("desk",)) is None
    assert day_send.sold_refusal(tmp_path, "n", "A", tue, ("zoo", "inc", "desk"))


def test_a_trip_lost_two_sessions_ago_counts_in_the_week_never_the_day(tmp_path: Path) -> None:
    """Blind review of #2843: the incubation's trips lost pounds, its new lines and its own
    standing, the desk's kept apart; a trip closed in the session before is the day's loss, one
    closed before that only the week's (pattern 27: one loss never refuses a week's buys)."""
    tue, wed = date(2025, 11, 11), date(2025, 11, 12)
    bars = {
        YARDSTICK: tuple(replace(BAR, day=d, open=Decimal(o)) for d, o in ((MON, 10), (tue, 5)))
    }
    broker = Pretend(bars, {})
    for on in (MON, tue):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    broker.open(MON)
    buy = incubation.buy(tmp_path, _decision("r", "VUAG"), YARDSTICK, Decimal(10), Decimal(1), None)
    book.send(tmp_path, broker, buy, incubation.SMALL)
    assert incubation.standing(tmp_path, tue) == Standing(Decimal(0), Decimal(0), 0)
    broker.open(tue)
    sale = Sale("20251111-inc_r-VUAG", YARDSTICK, buy.quantity)
    book.send(tmp_path, broker, sale, incubation.SMALL)
    lost = incubation.standing(tmp_path, wed)
    assert lost.day_loss == lost.week_loss > 0 and lost.new_lines == 0
    assert day_parts.standing(tmp_path, wed) == Standing(Decimal(0), Decimal(0), 0)
    thu = incubation.standing(tmp_path, date(2025, 11, 13))
    assert thu.day_loss == 0 and thu.week_loss == lost.week_loss
    assert incubation.standing(tmp_path, date(2025, 11, 17)) == Standing(
        Decimal(0), Decimal(0), 0
    )  # a new week


def test_the_incubate_file_hands_each_named_rule_and_refuses_an_unknown_one(
    tmp_path: Path,
) -> None:
    """No file is the switch off; each line names a rule of the desk's and its symbols."""
    assert incubation.handed(tmp_path) == ()
    (tmp_path / incubation.INCUBATE_ON).write_text("rsi2_pullback VUAG ISF\n\ndarvas_box SGLN\n")
    rsi2, darvas = strategy.STRATEGIES["rsi2_pullback"], breakouts.EPONYMOUS["darvas_box"]
    assert incubation.handed(tmp_path) == (
        incubation.Incubated("rsi2_pullback", rsi2, frozenset({"VUAG", "ISF"})),
        incubation.Incubated("darvas_box", darvas, frozenset({"SGLN"})),
    )
    (tmp_path / incubation.INCUBATE_ON).write_text("rsi2_pullback VUAG\nzoo_orb VUAG\n")
    with pytest.raises(ValueError, match="'zoo_orb' is no rule of the desk's"):
        incubation.handed(tmp_path)


def test_the_incubate_file_refuses_a_symbol_no_traded_line_has_naming_it(tmp_path: Path) -> None:
    """A mistyped symbol never leaves its rule trading nothing without a word (canon A2, A4)."""
    (tmp_path / incubation.INCUBATE_ON).write_text("rsi2_pullback VUAG VAUG\n")
    with pytest.raises(ValueError, match="'rsi2_pullback' names 'VAUG', on no traded line"):
        incubation.handed(tmp_path)


@pytest.mark.parametrize(("volume", "filled"), [(2_400, 24), (2_399, 0), (0, 0)])
def test_an_incubating_buy_over_one_per_cent_of_what_its_line_trades_is_refused_at_the_gate(
    tmp_path: Path, volume: int, filled: int
) -> None:
    """RB-388: 250 pounds, costs in, buys 24 shares at 10: 1% of 2,400 shares traded."""
    broker, bars = Pretend({LINES[0]: (BAR,)}, {}), [replace(BAR, volume=volume)]
    broker.open(MON)
    d, price = _decision("r", "A"), (Decimal(10), Decimal(1))
    whole = incubation.buy(tmp_path, d, LINES[0], *price, None).quantity
    sent = incubation._bought(
        tmp_path,
        broker,
        (MON, None),
        d,
        LINES[0],
        price,
        (),
        bars,
        {},
        lambda: None,
        lambda _: ({}, {}),
        replace(incubation.SMALL, market_capital=Decimal(10_000)),
    )
    assert whole == 24
    assert (sent.filled, "1% of the" in str(sent.reason)) == (filled, not filled)
