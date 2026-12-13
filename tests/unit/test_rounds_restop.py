"""A round moves each held line's stop to 10% under its own fill, once (R-RUNNER-220); and one
line at fault never stops a round's other lines (pattern 20)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
import test_placing as tp
from test_reports import AAPL, IITU
from test_running import DAY, DIP, FLAT_, ID, MON, RATES, VOLUME, WEEK, _desk

from desk import (
    bar_rounds,
    book,
    day,
    halt,
    intraday,
    orders,
    restop,
    rounds,
    running_notes,
    venues,
)
from desk.bars import Five, writing
from desk.book_parts import keep
from desk.broker import Disconnected, Fault, Fill, Pretend, Report
from desk.lines import LINES, YARDSTICK, Line
from desk.orders import Order, Refused, Sale, Settings
from desk.placing import NotCancelled, Unprotected
from desk.rollup import Candle
from desk.store import Bar
from desk.strategy import Action


def test_a_round_moves_each_held_lines_stop_under_its_fill_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    held = {"IB1T": ("4.8825", "4.6602"), "MSTR": ("104.92", "100.458")}
    fills = [Fill(f"x{s}", f"o-{s}", s, 1, Decimal(p), MON.date()) for s, (p, _) in held.items()]
    book._record(tmp_path, fills)
    sent: list[tuple[str, Decimal]] = []
    rests = {s: Decimal(old) for s, (_, old) in held.items()}

    class Broker:
        sides = staticmethod(lambda: (tuple((s, 1) for s in rests), ()))
        restop = staticmethod(lambda s, level: sent.append((s, level)))

    for venue in ("LSE", "US", "LSE"):  #: the last round finds the levels kept
        rounds._round(_desk(tmp_path)[0], Broker(), venue, MON)  # type: ignore[arg-type]
    assert sent == [("IB1T", Decimal("4.39425")), ("MSTR", Decimal("94.428"))]


def test_a_round_hands_the_day_each_lines_live_price_from_the_fast_store(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """R-MONEY-74: the latest ended five-minute bar today; none before one ends, never old."""
    seen: list[object] = []

    def trade(*_: object, live: object, **__: object) -> tuple[()]:
        seen.append(live)
        return ()

    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    desk, _ = _desk(tmp_path)
    opened = venues.hours("LSE", MON.date()).open
    prior = venues.hours("LSE", venues.sessions("LSE", date(2026, 11, 1), MON.date())[-2]).open
    hot = tmp_path / "live.db"
    with writing(hot) as store:  #: yesterday's, the first, the last ended, and one still forming
        at = {
            prior: 9,
            opened: 2,
            opened + timedelta(minutes=25): 3,
            opened + timedelta(minutes=30): 4,
        }
        store.five(YARDSTICK, [Five(t, *(Decimal(p),) * 4, 1) for t, p in at.items()])
    for minutes in (3, 30, 32):  #: no bar of today ended yet; one ends exactly now; one forming
        rounds._round(replace(desk, hot=hot), None, "LSE", opened + timedelta(minutes=minutes))  # type: ignore[arg-type]
    assert seen == [{}, {"VUAG": Decimal(3)}, {"VUAG": Decimal(3)}]


def test_a_held_line_left_out_of_a_round_is_told_apart_with_its_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    monkeypatch.setattr(restop, "move", lambda *_: {})
    book._record(tmp_path, [Fill("x", "o-IITU", "IITU", 1, Decimal(36), MON.date())])
    keep(tmp_path / book.STOPS, [book.LEVELS, ("o-IITU-stop", "32.4")])
    desk = _desk(tmp_path, IITU=FLAT_)[0]
    rounds._round(desk, None, "LSE", MON + DAY)  # type: ignore[arg-type]
    words = running_notes.notes(tmp_path)[-1].words
    assert "IITU held, not judged today: no bar of Mon 16 Nov; its stop rests at 32.4." in words
    assert (
        words.endswith("32.4.") and "Left out, parked or with no bar of Mon 16 Nov: VUAG." in words
    )
    assert "IITU, " not in words  # held: named apart, not in the plain list


def test_an_order_is_dated_the_session_before_today_on_its_own_venues_calendar(
    tmp_path: Path,
) -> None:
    # the Tuesday after Easter 2027: London was shut from Thursday, New York traded on Monday
    easter, thu = tp._paper(tmp_path, datetime(2027, 3, 30, 8, 5, tzinfo=UTC)), date(2027, 3, 25)
    wed = date(2027, 3, 24)
    for order, saying in (
        (Sale("20270325-x-IITU", IITU, 5, thu), "was not drilled"),  # it may go
        (Sale("20270324-x-IITU", IITU, 5, wed), "is not the session of LSE's next after"),
        (Sale("20270325-x-AAPL", AAPL, 5, thu), "is not the session of US's next after"),
    ):
        with pytest.raises(Refused, match=saying):
            easter.place(order)


@pytest.mark.parametrize(
    ("market", "held", "told"), [(True, 6, "3 shares done"), (False, 9, "0 shares")]
)
def test_a_round_sells_a_third_of_a_desk_holding_at_1r_and_tells_a_refused_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, market: bool, held: int, told: str
) -> None:
    """money-take-profit-thirds: the round hands restop its venue's saved bars, the room, the
    step's orders and the session it decided on: a holding closed at +1R (bought 40, stop 36)
    sells a third, dated that session as placing.Paper's own rule wants; one the broker has no
    market for is told in the round's words, and counts in the step's orders (the one cap)."""
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    monkeypatch.setattr(rounds, "TRADED", (IITU,))  #: the desk's test line, its tax apart
    flat = Decimal(45)
    bars = (*FLAT_[:-1], Bar(FLAT_[-1].day, flat, flat, flat, flat, VOLUME))
    monday = [Bar(MON.date(), flat, flat, flat, flat, VOLUME)] * market
    broker, bought = Pretend({IITU: (*bars, *monday)}, {}), bars[-3].day
    for on in (bought, MON.date()):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    broker.open(bought)
    buy = Order(ID, IITU, 9, Decimal(40), Decimal(1), Decimal(36), session=bought)
    book.send(tmp_path, broker, buy, Settings(Decimal(4750)))
    broker.open(MON.date())
    sales: list[Sale] = []
    place = broker.place

    def placed(order: Order | Sale) -> Report:
        sales.append(order)  # type: ignore[arg-type]
        return place(order)

    monkeypatch.setattr(broker, "place", placed)
    step: list[book.Sent] = []
    rounds._round(_desk(tmp_path, IITU=bars)[0], broker, "LSE", MON, step=step)  # type: ignore[arg-type]
    assert book.positions(tmp_path)["IITU"] == held
    words = running_notes.notes(tmp_path)[-1].words
    assert f"{ID}-tp1-d{bars[-1].day:%Y%m%d}, {told}" in words
    assert [s.order_id for s in step] == [s.order_id for s in sales]  #: counted in the cap
    with pytest.raises(Refused, match="was not drilled"):  #: dated as Paper's rule wants
        tp._paper(tmp_path, MON).place(sales[0])


AAA, BBB, CCC = (Line(s, "LSE", "GBP", 1) for s in ("AAA", "BBB", "CCC"))
ISF = next(line for line in LINES if line.symbol == "ISF")
LEVEL = tuple(Bar(b.day, *(Decimal(40),) * 4, VOLUME) for b in DIP)  #: held through, no signal
#: one line's fault, in its bars or its facts; in its order; or in the move of its stop
FACTS = ("stale bar", "no close", "no rate", "left LINES")
ORDERS: dict[str, Exception | Fault] = {
    "unlisted": Refused("not sent, the broker does not list AAA"),
    "rejected": Fault.REJECT,
    "not received": Fault.DISCONNECT,
    "disagrees": Unprotected("AAA: the account does not agree"),
}
STOPS: dict[str, Exception | Fault] = {
    "stop refused": Unprotected("AAA-stop: the broker ended the stop"),
    "stop's cancel refused": NotCancelled("the broker still lists as working"),
    "stop silent": TimeoutError("timed out"),
    "link lost": Disconnected("the gateway says 2110"),
    "two stops": ValueError("2 stops and 3 shares, none moved"),
}


def _fail(
    monkeypatch: pytest.MonkeyPatch, broker: Pretend, fault: str, failed: Exception | Fault | None
) -> None:
    """The broker that fails AAA alone: its order, or the move of its stop."""
    place, restop_ = broker.place, broker.restop

    def placed(order: Order | Sale) -> Report:
        if order.line.symbol != "AAA" or not isinstance(failed, Exception):
            return place(order)
        if fault == "disagrees":  #: the order has gone, then the account does not agree
            place(order)
        raise failed

    def moved(symbol: str, level: Decimal, zoo: bool = False) -> None:
        if symbol == "AAA" and fault in STOPS and isinstance(failed, Exception):
            raise failed
        restop_(symbol, level, zoo)

    monkeypatch.setattr(broker, "place", placed)
    monkeypatch.setattr(broker, "restop", moved)
    if isinstance(failed, Fault):
        broker._faults["AAA"] = failed


def _world(
    root: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> tuple[running_notes.Desk, Pretend]:
    """BBB held, its stop due a move; CCC a buy today; and AAA at fault: a buy today when the
    fault is its order's, else held."""
    buys, today, bought = fault in ORDERS, MON.date(), LEVEL[-5].day
    bad = replace(AAA, currency="USD") if fault == "no rate" else AAA
    monkeypatch.setitem(orders.FEES, ("LSE", "USD"), orders.FEES["LSE", "GBP"])
    seen = DIP if buys else LEVEL[:-1] if fault == "stale bar" else LEVEL
    if fault == "no close":
        seen = (*LEVEL[:-1], replace(LEVEL[-1], low=Decimal(0), close=Decimal(0)))
    saved = {bad: seen, BBB: LEVEL, CCC: DIP, ISF: tuple(b for b in WEEK if b.day < today)}
    opens = {bad: 36 if buys else 40, BBB: 40, CCC: 36}
    last = {x: (*LEVEL, Bar(today, *(Decimal(p),) * 4, VOLUME)) for x, p in opens.items()}
    broker = Pretend(last, {})
    desk = _desk(root)[0]  #: its caps on two like buys in one round are other tests'
    desk = replace(desk, room=replace(desk.room, open_risk=Decimal(1), correlation=Decimal(2)))
    broker.open(bought)
    book.record_rates(root, bought, RATES)
    for line in (BBB,) if buys else (bad, BBB):
        name, fx = f"{bought:%Y%m%d}-rsi2_pullback-{line.symbol}", RATES[line.currency]
        order = Order(name, line, 3, Decimal(44), fx, Decimal(35), session=bought)
        assert book.send(root, broker, order, desk.room).filled == 3
    broker.open(today)
    _fail(monkeypatch, broker, fault, {**ORDERS, **STOPS}.get(fault))
    traded = tuple(x for x in saved if not (x is AAA and fault == "left LINES"))
    for module in (rounds, bar_rounds, book, day):
        monkeypatch.setattr(module, "TRADED", traded)
    monkeypatch.setattr(day, "LINES", traded)
    kept = {line: bars for line, bars in saved.items() if line in traded}, set[str]()
    rates = {"GBP": Decimal(1)} if fault == "no rate" else RATES
    return replace(desk, held=lambda _: kept, rates=lambda _: rates), broker


@pytest.mark.parametrize(
    ("step", "fault"),
    [
        *(("daily", f) for f in (*FACTS, *ORDERS, *STOPS) if f != "disagrees"),
        *(("five-minute", f) for f in ("no rate", "left LINES", *ORDERS, *STOPS)),
    ],
)
def test_one_lines_fault_at_either_round_is_named_and_every_other_line_trades_and_moves_its_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, step: str, fault: str
) -> None:
    """THE ROUNDS' GATE OF PATTERN 20: one line at fault, each way in turn, at the daily and the
    five-minute round. Nothing is raised, the line is named, another line is bought and a third's
    stop moved, the kill switch off and no halt called. Two faults stop the desk by rule and are
    not here: an order the broker may hold (pattern 23), and a daily order the account disagrees
    on (R-PAPER-11); both are test_book_disagree's."""
    desk, broker = _world(tmp_path, monkeypatch, fault)
    listed = list[str]()
    if step == "daily":
        rounds._round(desk, broker, "LSE", MON, step=[])  # type: ignore[arg-type]
        listed = [b.reason for found in halt.morning(tmp_path, MON.date()).values() for b in found]
    else:
        bar = [Candle(MON, *(Decimal(36),) * 4, 1, "ibkr")]
        buys = ["AAA", "CCC"] if fault in ("no rate", *ORDERS) else ["CCC"]
        asked = [intraday.IntradayDecision("flip", s, MON, Action.BUY) for s in buys]
        monkeypatch.setattr(bar_rounds, "LINES", (*desk.held(MON.date())[0],))
        monkeypatch.setattr(bar_rounds, "QUOTED", dict.fromkeys(("AAA", "CCC"), Decimal("0.0005")))
        monkeypatch.setattr(bar_rounds, "_latest", lambda *_: dict.fromkeys(buys, bar))
        monkeypatch.setattr(intraday, "today", lambda *_: asked)
        bar_rounds._intraday(replace(desk, rules={"flip": Mock()}), broker, "LSE", MON, [])  # type: ignore[arg-type]
    words = "; ".join([*listed, *(note.words for note in running_notes.notes(tmp_path))])
    assert "AAA" in words, "the line at fault is named"
    assert book.positions(tmp_path)["CCC"] == 26, words
    assert broker.resting_stops()["BBB"][1] == 36, "its stop is under its fill"
    assert book.killed(tmp_path) is None and not halt.in_force(tmp_path)
