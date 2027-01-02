"""A round moves each held line's stop to 10% under its own fill, once (R-RUNNER-220); and one
line at fault never stops a round's other lines (pattern 20)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import astuple, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
import test_placing as tp
from test_balanced import quiet
from test_paper import AAPL_STOP
from test_reports import AAPL, CENT, IITU
from test_running import DAY, DIP, FLAT_, MON, RATES, VOLUME, WEEK, _desk

from desk import (
    bar_rounds,
    book,
    clearance,
    day,
    day_send,
    halt,
    intraday,
    kill,
    listing,
    orders,
    paper,
    placing,
    restop,
    rounds,
    running,
    running_notes,
    venues,
)
from desk.bars import Five, writing
from desk.book_parts import keep
from desk.broker import Disconnected, Fault, Fill, Pretend, Report
from desk.lines import LINES, YARDSTICK, Line
from desk.listing import Listing
from desk.orders import Order, Refused, Sale, Settings
from desk.paper import Account, Holding, Resting
from desk.placing import NotCancelled, Stop, Unprotected
from desk.rollup import Candle
from desk.store import Bar
from desk.strategy import STRATEGIES, Action

#: a desk buy under a rule outside the five: it keeps its trail and its thirds
OUTSIDE = "20261113-ema_9_21-IITU"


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
    for module in (rounds, bar_rounds):
        monkeypatch.setattr(module, "TRADED", (IITU,))  #: the desk's test line, its tax apart
    flat = Decimal(45)
    bars = (*FLAT_[:-1], Bar(FLAT_[-1].day, flat, flat, flat, flat, VOLUME))
    monday = [Bar(MON.date(), flat, flat, flat, flat, VOLUME)] * market
    broker, bought = Pretend({IITU: (*bars, *monday)}, {}), bars[-3].day
    for on in (bought, MON.date()):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    broker.open(bought)
    buy = Order(OUTSIDE, IITU, 9, Decimal(40), Decimal(1), Decimal(36), session=bought)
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
    assert f"{OUTSIDE}-tp1-d{bars[-1].day:%Y%m%d}, {told}" in words
    assert [s.order_id for s in step] == [s.order_id for s in sales]  #: counted in the cap
    with pytest.raises(Refused, match="was not drilled"):  #: dated as Paper's rule wants
        tp._paper(tmp_path, MON).place(sales[0])


@pytest.mark.parametrize("shut", [True, False])
def test_a_pass_after_the_close_moves_the_stop_and_sends_no_part_filled_third_again(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shut: bool
) -> None:
    """RB-371: a round begun before the close can reach its stop pass after it. Two of a third of
    three are sold: the last is sent again only while the market trades; the stop moves always."""
    monkeypatch.setattr(bar_rounds, "TRADED", (IITU,))
    close = venues.hours("LSE", MON.date()).close
    bought, today = FLAT_[-3].day, FLAT_[-1].day
    up = (*FLAT_[:-1], Bar(today, *(Decimal(45),) * 4, VOLUME))
    fills = [
        Fill("1", OUTSIDE, "IITU", 9, Decimal(40), bought),
        Fill("2", f"{OUTSIDE}-tp1-d{today:%Y%m%d}", "IITU", -2, Decimal(45), today),
    ]
    keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    keep(tmp_path / book.STOPS, [book.LEVELS, (f"{OUTSIDE}-stop", Decimal(36))])
    sold, moved = list[str](), list[str]()

    def sent(_r: Path, _b: object, sale: Sale, *_: object, **__: object) -> book.Sent:
        sold.append(sale.order_id)
        return book.Sent(sale.order_id, sale.quantity, None, None)

    monkeypatch.setattr(day_send, "_send", sent)
    broker = Mock(restop=lambda symbol, *_: moved.append(symbol), report=lambda _: None)
    broker.sides.return_value = [{"IITU": 7}, {}]
    now = close - timedelta(seconds=10)
    desk = replace(_desk(tmp_path, IITU=up)[0], clock=lambda: close if shut else now)
    bar_rounds._stops(desk, broker, "LSE", now, [])
    assert moved == ["IITU"]
    assert len(sold) == (0 if shut else 1), sold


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
    quiet(root, today)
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
    on (R-PAPER-11); both are test_book_disagree's. A broker silent on one stop is the third: its
    waits are the step's time, so no other stop is asked for in that pass."""
    desk, broker = _world(tmp_path, monkeypatch, fault)
    listed, placed = list[str](), list[book.Sent]()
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
        live = replace(
            desk, rules={"flip": Mock(return_value=Mock(span=intraday.Span.FIVE_MINUTES))}
        )
        bar_rounds._intraday(live, broker, "LSE", MON, placed)  # type: ignore[arg-type]
    words = "; ".join([*listed, *(note.words for note in running_notes.notes(tmp_path))])
    assert "AAA" in words, "the line at fault is named"
    assert book.positions(tmp_path)["CCC"] == 26, words
    #: the broker silent on AAA is asked of no other stop in that pass: named, and owed
    rests, owed = broker.resting_stops()["BBB"][1], restop.stops_owed(tmp_path, MON, "LSE")
    assert rests == (35 if fault == "stop silent" else 36), "its stop is under its fill"
    assert (fault == "stop silent") == ("BBB: its stop not moved" in words and "not asked" in words)
    assert owed is (fault in STOPS), "a stop not moved is owed at the next step"
    assert book.killed(tmp_path) is None and not halt.in_force(tmp_path)
    if (step, fault) == ("five-minute", "disagrees"):
        gone = f"{MON:%Y%m%d}-flip-AAA-{MON:%H%M}B"
        answers = [s for s in placed if s.order_id == gone]
        assert [(s.filled, s.blocker) for s in answers] == [(26, halt.Blocker.BROKER)]
        assert "does not agree" in str(answers[0].reason)


class _Paper:
    """The paper account of AAA and BBB behind the real placing.Paper: three shares of each, under
    a stop at 35. The first cancel of a stop of AAA's goes wrong: refused, unanswered, or sold."""

    def __init__(self, patch: pytest.MonkeyPatch, root: Path, fault: str) -> None:
        self.fault, self.sold, self.checks = fault, list[Fill](), 0
        self.held = {"AAA": 3, "BBB": 3}
        self.listed = {
            x.symbol: Listing(x, n, "LSEETF", 100, CENT) for n, x in (("1", AAA), ("2", BBB))
        }
        self.numbers, self.stops = iter(range(50, 99)), list[Resting]()
        bought = LEVEL[-5].day
        fills = [Fill(s, f"d-r-{s}", s, 3, Decimal(40), bought) for s in self.held]
        book._record(root, fills)
        keep(
            root / book.STOPS, [book.LEVELS, *((f"{f.order_id}-stop", Decimal(35)) for f in fills)]
        )
        book.record_rates(root, bought, RATES)
        kill.drill(root, MON)
        for line in self.listed.values():
            self._rest(line, Stop(Decimal(3), Decimal(3500), f"d-r-{line.line.symbol}-stop"))
        checked = clearance.check
        traded = (AAA, BBB)
        for module in (rounds, bar_rounds, book, clearance, running):
            patch.setattr(module, "TRADED", traded)
        patch.setattr(listing, "kept", lambda *_: self.listed)
        patch.setattr(paper, "read", lambda _door: self._account())
        patch.setattr(paper, "dial", lambda talk: talk(None, None))
        patch.setattr(placing, "_rest", lambda _w, _s, line, due, _d: self._rest(line, due))
        patch.setattr(placing.Paper, "_cancelled", lambda _, stops: self._cancelled(stops))
        patch.setattr(placing.Paper, "fills", lambda _: tuple(self.sold))

        def check(*given: Any) -> clearance.Check:
            self.checks += 1
            return checked(*given)

        patch.setattr(clearance, "check", check)

    def _account(self) -> Account:
        rows = (Holding("DU1", s, "STK", "GBP", Decimal(n)) for s, n in self.held.items() if n)
        return Account(tuple(rows), tuple(self.stops))

    def _rest(self, listed: Listing, due: Stop) -> None:
        made = replace(AAPL_STOP, symbol=listed.line.symbol, contract=listed.contract, ref=due.ref)
        number, level = str(next(self.numbers)), due.level
        made = replace(made, client=str(paper.DESK), number=number, level=level)
        self.stops.append(replace(made, shares=due.shares, left=due.shares))

    def _cancelled(self, numbers: Mapping[str, str]) -> dict[str, str]:
        fault = self.fault if any("AAA" in ref for ref in numbers.values()) else ""
        self.fault = "" if fault else self.fault
        if fault == "unanswered":
            raise TimeoutError("timed out")
        if fault == "refused":
            raise NotCancelled("the broker still lists as working")
        self.stops = [o for o in self.stops if o.number not in numbers]
        if fault == "sold":
            self.held["AAA"] = 0
            self.sold.append(Fill("x1", "d-r-AAA-stop", "AAA", -3, Decimal(35), MON.date()))
        return dict.fromkeys(numbers, "Filled" if fault else "Cancelled")


@pytest.mark.parametrize("fault", ["", "unanswered", "refused", "sold"])
def test_a_stop_move_that_fails_is_owed_until_the_line_is_under_one_stop_and_no_order_goes_twice(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    """The broker rests the new stop before it cancels the old, so a cancel refused or unanswered
    leaves AAA under two, and one that sold leaves a stop on no shares. Over four steps: the next
    step checks the account, the line is left under one stop and the pass is made again, till none
    is owed; the venue's orders are asked for once, and he is told."""
    account, trades = _Paper(monkeypatch, tmp_path, fault), Mock(return_value=())
    monkeypatch.setattr(day, "trade", trades)
    monkeypatch.setattr(running, "_owed", lambda *_: [])
    bars = {AAA: LEVEL, BBB: LEVEL}
    desk = replace(_desk(tmp_path)[0], held=lambda _: (bars, set[str]()))
    checks, rests = list[int](), list[list[str]]()
    for n in range(4):
        before = account.checks
        seen = Mock(unread={})
        running._work(desk, MON + n * timedelta(minutes=5), seen)
        checks.append(account.checks - before)
        rests.append(sorted(f"{o.symbol} {o.left} at {o.level:.0f}" for o in account.stops))
    one = ["AAA 3 at 3600"] * (fault != "sold")
    assert rests[-1] == [*one, "BBB 3 at 3600"], "one stop of the right size and level"
    assert checks == ([1, 2, 0, 0] if fault else [1, 0, 0, 0]), "the next step put it right"
    assert trades.call_count == 1, "no order of the round is asked for twice"
    told = [n.what for n in running_notes.notes(tmp_path) if n.what.startswith("stops-")]
    assert told == (["stops-owed LSE", "stops-done LSE"] if fault else [])
    assert not restop.stops_owed(tmp_path, MON, "LSE")


def test_a_stop_owed_is_moved_to_its_trail_by_a_round_made_again_for_another_lines_order(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """AAA's stop is refused once, then the round is made again for BBB's order alone: AAA is
    still judged by its own bars and raised to its trail, never told done at the lower level."""
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    for module in (rounds, bar_rounds):
        monkeypatch.setattr(module, "TRADED", (AAA, BBB))
    bought = LEVEL[-5].day
    book._record(
        tmp_path, [Fill(f"x{s}", f"d-r-{s}", s, 3, Decimal(40), bought) for s in ("AAA", "BBB")]
    )
    up = [*LEVEL[:-1], replace(LEVEL[-1], high=Decimal(50), close=Decimal(50))]
    moved: list[tuple[str, Decimal]] = []
    refuse = ["AAA"]

    class Broker:
        sides = staticmethod(lambda: ((("AAA", 3), ("BBB", 3)), ()))

        @staticmethod
        def restop(symbol: str, level: Decimal) -> None:
            if symbol in refuse:
                refuse.remove(symbol)
                raise NotCancelled("the broker still lists as working")
            moved.append((symbol, level))

    desk = replace(_desk(tmp_path)[0], held=lambda _: ({AAA: up, BBB: up}, set[str]()))
    rounds._round(desk, Broker(), "LSE", MON)  # type: ignore[arg-type]
    assert [s for s, _ in moved] == ["BBB"]
    assert restop.stops_owed(tmp_path, MON, "LSE")
    rounds._round(desk, Broker(), "LSE", MON, only=("BBB",))  # type: ignore[arg-type]
    assert moved[1:] == [("AAA", moved[0][1])] and moved[0][1] > 40
    assert not restop.stops_owed(tmp_path, MON, "LSE")


def test_a_stop_refused_at_every_round_is_told_once_that_day_for_its_line_and_still_tried(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """13 Dec: a stop refused at every round was told at each, by the daily and the five-minute
    round. Now the first refusal of a line's stop that day is one message naming it; later rounds
    try it again, keep it on the record and say nothing more; another line, or the next day, is
    told. No stop moves differently."""
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    for module in (rounds, bar_rounds):
        monkeypatch.setattr(module, "TRADED", (AAA, BBB))
    bought = LEVEL[-5].day
    book._record(
        tmp_path, [Fill(f"x{s}", f"d-r-{s}", s, 3, Decimal(40), bought) for s in ("AAA", "BBB")]
    )
    up = [*LEVEL[:-1], replace(LEVEL[-1], high=Decimal(50), close=Decimal(50))]
    tries, refused = list[str](), ["AAA"]

    class Broker:
        sides = staticmethod(lambda: ((("AAA", 3), ("BBB", 3)), ()))

        @staticmethod
        def restop(symbol: str, _level: Decimal) -> None:
            tries.append(symbol)
            if symbol in refused:
                raise NotCancelled("the broker still lists as working")

    desk = replace(_desk(tmp_path)[0], held=lambda _: ({AAA: up, BBB: up}, set[str]()))
    day_ = MON.date()

    def told() -> list[str]:
        return [n.what for n in running_notes.notes(tmp_path) if n.what.startswith("stop-refused")]

    for n in range(3):  #: the daily round, then the five-minute pass, at several steps
        rounds._round(desk, Broker(), "LSE", MON + n * timedelta(minutes=5))  # type: ignore[arg-type]
        at = MON + timedelta(minutes=n)
        bar_rounds._restop(desk, Broker(), "LSE", at, {AAA: up}, day_, [], lambda *_: None)  # type: ignore[arg-type]
    assert tries.count("AAA") >= 6 and len(told()) == 1, "tried every round, told once"
    assert "AAA" in next(n.words for n in running_notes.notes(tmp_path) if n.what in told())
    rounds_said = " ".join(n.words for n in running_notes.notes(tmp_path) if "orders" in n.what)
    assert "its stop not moved" not in rounds_said, "the round's own note repeats nothing"
    refused.append("BBB")  #: BBB's stop is due a rise now
    high = [*LEVEL[:-1], replace(LEVEL[-1], high=Decimal(60), close=Decimal(60))]
    desk = replace(desk, held=lambda _: ({AAA: up, BBB: high}, set[str]()))
    rounds._round(desk, Broker(), "LSE", MON + timedelta(minutes=20))  # type: ignore[arg-type]
    assert len(told()) == 2, "a second line's refusal is told"
    bar_rounds._restop(desk, Broker(), "LSE", MON + DAY, {AAA: up}, day_, [], lambda *_: None)  # type: ignore[arg-type]
    assert len(told()) == 4, "both lines told again the next day"


def test_a_stop_move_owed_on_a_parked_line_is_still_said_to_be_owed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """AAA's move to its trail is refused, then AAA is parked (no fit bars) at the next step: the
    record still says a move is owed, naming AAA, and when its bars are fit again it is moved."""
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    for module in (rounds, bar_rounds):
        monkeypatch.setattr(module, "TRADED", (AAA, BBB))
    bought = LEVEL[-5].day
    book._record(
        tmp_path, [Fill(f"x{s}", f"d-r-{s}", s, 3, Decimal(40), bought) for s in ("AAA", "BBB")]
    )
    up = [*LEVEL[:-1], replace(LEVEL[-1], high=Decimal(50), close=Decimal(43))]
    moved: list[tuple[str, Decimal]] = []
    refuse = ["AAA"]

    class Broker:
        sides = staticmethod(lambda: ((("AAA", 3), ("BBB", 3)), ()))

        @staticmethod
        def restop(symbol: str, level: Decimal) -> None:
            if symbol in refuse:
                refuse.remove(symbol)
                raise NotCancelled("the broker still lists as working")
            moved.append((symbol, level))

    def round_(fit: dict[Line, list[Bar]], minutes: int) -> None:
        desk = replace(_desk(tmp_path)[0], held=lambda _: (fit, set[str]()))
        rounds._round(desk, Broker(), "LSE", MON + timedelta(minutes=minutes))  # type: ignore[arg-type]

    round_({AAA: up, BBB: up}, 0)
    round_({BBB: up}, 5)
    answers = list[book.Sent]()
    restop.move(tmp_path, Broker(), (AAA, BBB), {BBB: up}, None, answers, MON.date(), None, "US")  # type: ignore[arg-type]
    assert not [
        s for s in answers if "owed" in str(s.reason)
    ], "another market's pass never says it"
    assert any(k.endswith("-owed") for k in book.levels(tmp_path)), "nor clears AAA's mark"
    round_({BBB: up}, 6)
    assert restop.stops_owed(tmp_path, MON, "LSE"), "still owed at AAA's next parked step"
    told = [n.words for n in running_notes.notes(tmp_path) if n.what == "stops-done LSE"]
    assert restop.stops_owed(tmp_path, MON, "LSE") and not told, "owed while AAA is parked"
    round_({AAA: up, BBB: up}, 10)
    assert moved[-1] == ("AAA", Decimal("41.5")), "AAA raised to its trail once fit"
    assert not restop.stops_owed(tmp_path, MON, "LSE")


def test_six_stops_not_moved_never_carry_an_order_of_the_rounds() -> None:
    """A stop's move is none of the round's orders, so its faults take none of their places."""
    stops = [book.Sent(f"o-{n}-stop", 0, "not moved", halt.Blocker.BROKER) for n in range(6)]
    refused = book.Sent("o-7", 0, "refused", halt.Blocker.BROKER)
    assert (day_send._asked(stops), day_send._asked([*stops, refused])) == (0, 1)


def test_a_line_left_unasked_by_a_silent_broker_is_asked_first_at_the_next_step(
    tmp_path: Path,
) -> None:
    """13 Dec: the broker silent on the first of three stops, the two behind it were left unasked
    step after step. The two left unasked go first at the next step."""
    names = "ABC"
    rows = [Fill(f"x-{n}", f"d-rule-{n}", n, 5, Decimal(10), LEVEL[0].day) for n in names]
    keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, rows)])
    asked = list[str]()

    def ask(symbol: str, *_: object) -> None:
        asked.append(symbol)
        if symbol == "A" and len(asked) == 1:
            raise TimeoutError("timed out")

    broker = Mock(restop=ask)
    broker.sides.return_value = [[(n, 5) for n in names], []]
    lines = [Line(n, "LSE", "GBP", 1) for n in names]
    flat = {line: [Bar(LEVEL[0].day, *(Decimal(10),) * 4, 10**7)] for line in lines}
    for _ in range(2):
        restop.move(tmp_path, broker, flat, None, None, [])
    assert asked[1:3] == ["B", "C"] and asked[3] == "A", f"the unasked go first: {asked}"


@pytest.mark.parametrize(
    "fault", [Disconnected("the gateway says 2110"), TimeoutError("timed out")]
)
def test_a_broker_fault_on_one_lines_profit_names_it_and_every_other_line_goes_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: Exception
) -> None:
    """13 Dec: the link dropped (or the broker was silent) on the first of three lines' profit
    question: the pass ended, the second's third was not sold, the third's refused stop not named.
    Now the first is named with the broker's words, the second sells its third, the third's stop is
    named and owed, and nothing is raised."""
    bought, today, names = LEVEL[0].day, LEVEL[-1].day, "ABC"
    lines = [Line(n, "LSE", "GBP", 1) for n in names]
    ids = {n: f"{bought:%Y%m%d}-ema_9_21-{n}" for n in names}
    rows = [Fill(f"x-{n}", ids[n], n, 9, Decimal(44 if n == "C" else 40), bought) for n in names]
    keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, rows)])
    keep(tmp_path / book.STOPS, [book.LEVELS, *((f"{i}-stop", Decimal(36)) for i in ids.values())])
    closes = {
        line: [Bar(d, *(Decimal(p),) * 4, VOLUME) for d, p in ((bought, 40), (today, 45))]
        for line in lines
    }

    def ask(symbol: str, *_: object) -> None:
        if symbol == "C":
            raise Unprotected("C-stop: the broker ended the stop")

    def report(order_id: str) -> None:
        if "-A-" in order_id:
            raise fault

    sold = list[str]()

    def sent(_r: Path, _b: object, sale: Sale, *_: object, **__: object) -> book.Sent:
        sold.append(sale.order_id)
        return book.Sent(sale.order_id, sale.quantity, None, None)

    monkeypatch.setattr(day_send, "_send", sent)
    broker = Mock(restop=ask, report=report)
    broker.sides.return_value = [[(n, 9) for n in names], []]
    answers = list[book.Sent]()
    restop.move(tmp_path, broker, lines, closes, Settings(Decimal(4750)), answers, today)
    named = {a.order_id: str(a.reason) for a in answers}
    assert str(fault) in named[f"{ids['A']}-tp1"] and "A" in named[f"{ids['A']}-tp1"]
    silent = isinstance(fault, TimeoutError)  #: a silent broker is asked no more in the pass
    assert [s.rsplit("-d", 1)[0] for s in sold] == ([] if silent else [f"{ids['B']}-tp1"])
    assert ("silent" in named.get(f"{ids['B']}-tp1", "")) is silent
    assert "C: its stop not moved" in named[f"{ids['C']}-stop"]


@pytest.mark.parametrize("place", ["due stops", "raise to the buy price"])
def test_a_broker_that_refuses_its_list_of_stops_is_named_and_no_level_is_lost(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, place: str
) -> None:
    """13 Dec: both asks for the broker's resting stops sat outside every guard, so one refused
    list ended the pass unnamed. Refused at either, with two lines due: named in the broker's
    words once a stop, the levels kept as they were, both stops owed, nothing moved, no fault."""
    day_, names = LEVEL[0].day, "AB"
    lines = [Line(n, "LSE", "GBP", 1) for n in names]
    ids = {n: f"{day_:%Y%m%d}-ema_9_21-{n}" for n in names}
    rows = [Fill(f"x-{n}", ids[n], n, 9, Decimal(40), day_) for n in names]
    keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, rows)])
    raised = place == "raise to the buy price"
    held = {f"{i}-stop": Decimal(36) for i in ids.values()} if raised else {}
    held |= {f"{i}-risk": Decimal(4) for i in ids.values()} if raised else {}
    keep(tmp_path / book.STOPS, [book.LEVELS, *held.items()])
    if raised:
        monkeypatch.setattr(restop, "_sold", lambda _r: {f"{i}-tp1": 3 for i in ids.values()})
    broker = Mock()
    broker.sides.side_effect = Disconnected("the gateway says 2110")
    closes = {line: [Bar(day_, *(Decimal(40),) * 4, VOLUME)] for line in lines}
    answers = list[book.Sent]()
    restop.move(tmp_path, broker, lines, closes, Settings(Decimal(4750)), answers, day_)
    said = {a.order_id: str(a.reason) for a in answers if a.order_id.endswith("-stop")}
    assert sorted(said) == sorted(f"{i}-stop" for i in ids.values()), "each stop named once"
    assert all("2110" in words for words in said.values()), said
    assert not broker.restop.called and book.levels(tmp_path).keys() >= held.keys()
    assert all(book.levels(tmp_path)[k] == v for k, v in held.items())
    assert {f"{i}{restop.OWED_MARK}" for i in ids.values()} <= book.levels(tmp_path).keys()


def test_the_owed_record_of_a_venues_stops_is_written_and_read_by_the_stop_mover_alone(
    tmp_path: Path,
) -> None:
    """A failed stop move is owed at the next step, then cleared; the record is restop's own."""
    told = list[str]()
    say = lambda what, _: told.append(what)  # noqa: E731
    failed = [book.Sent("o-1-stop", 0, "not moved", halt.Blocker.BROKER)]
    restop.settle(tmp_path, MON, "LSE", failed, say)
    restop.settle(tmp_path, MON, "LSE", failed, say)
    assert restop.stops_owed(tmp_path, MON + timedelta(minutes=5), "LSE")
    restop.settle(tmp_path, MON + timedelta(minutes=5), "LSE", [], say)
    assert not restop.stops_owed(tmp_path, MON + timedelta(minutes=10), "LSE")
    assert told == ["stops-owed LSE", "stops-done LSE"], "each change told once"
    for module in (bar_rounds, rounds):
        assert not {"stops_owed", "STOPS_OWED", "STOP_LEFT"} & set(vars(module))


@pytest.mark.parametrize("call", ["restop", "report", "sides"])
def test_every_broker_call_the_stop_pass_makes_failing_on_one_line_names_it_and_every_other_line_goes_on(  # noqa: E501 - the named check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, call: str
) -> None:
    """Pattern 28, 11-13 Dec: each call the stop pass makes got its own guard once its fault was
    met. Now one door asks them all: each of the stop's move, the sale's question and the list of
    stops, failing on the first of three lines, names that line in the broker's words and the
    other two go on."""
    bought, today, names = LEVEL[0].day, LEVEL[-1].day, "ABC"
    lines = [Line(n, "LSE", "GBP", 1) for n in names]
    ids = {n: f"{bought:%Y%m%d}-ema_9_21-{n}" for n in names}
    rows = [Fill(f"x-{n}", ids[n], n, 9, Decimal(40), bought) for n in names]
    keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, rows)])
    level, held = Decimal({"report": 44}.get(call, 36)), call != "restop"  #: none else due
    first = [(f"{i}-stop", level) for i in ids.values()] * held
    first += [(f"{i}-risk", Decimal(4)) for i in ids.values()] * held
    keep(tmp_path / book.STOPS, [book.LEVELS, *first])
    closes = {
        line: [
            Bar(d, *(Decimal(p),) * 4, VOLUME)
            for d, p in ((bought, 40), (today, 45 if call == "report" else 40))
        ]
        for line in lines
    }
    fault, moved, sold = Disconnected("the gateway says 2110"), list[str](), list[str]()

    def restop_(symbol: str, *_: object) -> None:
        if (symbol, call) == ("A", "restop"):
            raise fault
        moved.append(symbol)

    def report(order_id: str) -> None:
        if "-A-" in order_id:
            raise fault

    def sides() -> list[list[tuple[str, int]]]:
        if (call, moved) == ("sides", []):
            moved.append("-")
            raise fault
        return [[(n, 9) for n in names], []]

    def sent(_r: Path, _b: object, sale: Sale, *_: object, **__: object) -> book.Sent:
        sold.append(sale.order_id.split("-d")[0])
        return book.Sent(sale.order_id, sale.quantity, None, None)

    monkeypatch.setattr(day_send, "_send", sent)
    owned = list(ids.values())[: 3 * (call == "sides")]  #: the sides case has its first third sold
    monkeypatch.setattr(restop, "_sold", lambda _r: {f"{i}-tp1": 3 for i in owned})
    answers = list[book.Sent]()
    broker = Mock(restop=restop_, report=report, sides=sides)
    room = None if call == "restop" else Settings(Decimal(4750))
    restop.move(tmp_path, broker, lines, closes, room, answers, today)
    named = {a.order_id: str(a.reason) for a in answers if a.reason}
    one = f"{ids['A']}-{'tp1' if call == 'report' else 'stop'}"
    assert list(named) == [one] and "A" in named[one] and "2110" in named[one], named
    got: dict[str, tuple[list[str], list[str]]]
    got = {"restop": (["B", "C"], []), "sides": (["B", "C"], [])}
    got["report"] = ([], [f"{ids['B']}-tp1", f"{ids['C']}-tp1"])
    assert (moved[call == "sides" :], sold) == got[call], (moved, sold)


def test_a_desk_buy_outside_the_five_sells_its_thirds_and_names_a_broker_fault(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-1100: with no profit taken on a buy of the five, every test of the thirds still holds."""
    whole = restop._profits

    def others(root: Path, broker: Any, held: Any, *rest: Any) -> None:
        kept = {o: buy for o, buy in held.items() if o.split("-")[1] not in STRATEGIES}
        whole(root, broker, kept, *rest)

    monkeypatch.setattr(restop, "_profits", others)
    thirds = test_a_round_sells_a_third_of_a_desk_holding_at_1r_and_tells_a_refused_one
    late = test_a_pass_after_the_close_moves_the_stop_and_sends_no_part_filled_third_again
    fault = test_a_broker_fault_on_one_lines_profit_names_it_and_every_other_line_goes_on
    lists = test_a_broker_that_refuses_its_list_of_stops_is_named_and_no_level_is_lost
    calls = test_every_broker_call_the_stop_pass_makes_failing_on_one_line_names_it_and_every_other_line_goes_on  # noqa: E501 - the test's own name
    cases: list[tuple[Any, tuple[Any, ...]]] = [
        *((thirds, x) for x in ((True, 6, "3 shares done"), (False, 9, "0 shares"))),
        *((late, (x,)) for x in (True, False)),
        *((fault, (x("the gateway says 2110"),)) for x in (Disconnected, TimeoutError)),
        *((lists, (x,)) for x in ("due stops", "raise to the buy price")),
        *((calls, (x,)) for x in ("restop", "report", "sides")),
    ]
    for n, (case, given) in enumerate(cases):
        (root := tmp_path / str(n)).mkdir()
        with monkeypatch.context() as patch:
            case(patch, root, *given)
