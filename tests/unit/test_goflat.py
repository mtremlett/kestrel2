"""Go flat: the flag appears mid-day, the next step sells every held line and buys nothing, the
state reads 'go flat since HH:MM', and taking the flag away resumes nothing until his lift."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, goflat, halt, placing
from desk.broker import Broker, Fault, Pretend
from desk.halt import OPERATOR, Stopped
from desk.lines import LINES, TRADED
from desk.orders import Order, Sale, Settings
from desk.store import Bar

ROOM, FRI, MON = Settings(Decimal(100_000)), date(2026, 11, 13), date(2026, 11, 16)
LINE = next(line for line in LINES if line.venue == "LSE" and line.currency == "GBP")
NOON = datetime(2026, 11, 16, 12, 5, tzinfo=UTC)


def test_the_flag_sells_every_held_line_and_the_lift_alone_resumes(tmp_path: Path) -> None:
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (FRI, MON))
    broker = Pretend({LINE: bars}, {})
    broker.open(FRI)
    buy = Order(f"{FRI:%Y%m%d}-test-{LINE.symbol}", LINE, 10, Decimal(50), Decimal(1), Decimal(45))
    book.send(tmp_path, broker, buy, ROOM)
    broker.open(MON)

    assert goflat.step(tmp_path, broker, ROOM, NOON) == []  # no flag: nothing happens
    assert goflat.state(tmp_path) is None
    (tmp_path / goflat.FLAG).touch()
    assert "10 of 10 shares sold" in goflat.step(tmp_path, broker, ROOM, NOON)[0]
    assert book.positions(tmp_path) == {}
    assert broker.submitted() == (buy.order_id, f"20261113-goflat-{LINE.symbol}")
    assert goflat.state(tmp_path) == "go flat since 12:05"

    (tmp_path / goflat.FLAG).unlink()
    goflat.step(tmp_path, broker, ROOM, NOON)
    with pytest.raises(Stopped, match="halt is in force"):
        book.send(tmp_path, broker, replace(buy, order_id="20261116-test-x"), ROOM)
    assert (calling := goflat.called(tmp_path))
    halt.lift(tmp_path, calling, NOON, "his lift", OPERATOR)
    assert goflat.state(tmp_path) is None


class Spy(Pretend):
    """A pretend broker that counts the cancels asked of it."""

    asked = 0

    def cancel(self) -> tuple[str, ...]:
        """Count the ask."""
        self.asked += 1
        return super().cancel()


def test_the_flag_also_asks_the_broker_to_cancel_working_buys(tmp_path: Path) -> None:
    broker = Spy({}, {})
    (tmp_path / goflat.FLAG).touch()
    goflat.step(tmp_path, broker, ROOM, NOON)
    assert broker.asked == 1


def test_go_flat_sells_every_other_line_when_one_line_cannot_be_sold(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gone, wary, sold = three = [x for x in TRADED if x.venue == "LSE" and x.currency == "GBP"][:3]
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (FRI, MON))
    broker, send = Pretend(dict.fromkeys(three, bars), {}), book.send
    broker.open(FRI)
    for x in three:
        order = Order(f"{FRI:%Y%m%d}-t-{x.symbol}", x, 10, Decimal(50), Decimal(1), Decimal(45))
        send(tmp_path, broker, order, ROOM)
    broker.open(MON)

    def disagrees(root: Path, broker: Broker, order: Order | Sale, room: Settings) -> book.Sent:
        if order.line == wary:
            raise placing.Unprotected(f"{order.order_id}: the account does not agree")
        return send(root, broker, order, room)

    monkeypatch.setattr(book, "send", disagrees)
    monkeypatch.setattr(goflat, "TRADED", tuple(x for x in TRADED if x != gone))
    (tmp_path / goflat.FLAG).touch()
    said = goflat.step(tmp_path, broker, ROOM, NOON)
    assert book.positions(tmp_path) == {gone.symbol: 10, wary.symbol: 10}
    assert f"{gone.symbol}: 10 shares held, not a traded line: not sold" in said
    assert any("does not agree" in words for words in said)
    assert any(f"goflat-{sold.symbol}: 10 of 10 shares sold" in words for words in said)


def test_go_flat_names_a_line_held_short_and_still_sells_the_rest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    short, held = [x for x in TRADED if x.venue == "LSE" and x.currency == "GBP"][:2]
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (FRI, MON))
    broker = Pretend(dict.fromkeys((short, held), bars), {})
    broker.open(FRI)
    order = Order(f"{FRI:%Y%m%d}-t-{held.symbol}", held, 10, Decimal(50), Decimal(1), Decimal(45))
    book.send(tmp_path, broker, order, ROOM)
    broker.open(MON)
    both = {short.symbol: -1, held.symbol: 10}
    monkeypatch.setattr(book, "positions", lambda _root: both)
    (tmp_path / goflat.FLAG).touch()
    said = goflat.step(tmp_path, broker, ROOM, NOON)
    assert (
        f"{short.symbol}: held short -1 shares: no order sent, left to the day's buy-back" in said
    )
    assert any(f"goflat-{held.symbol}: 10 of 10 shares sold" in words for words in said)
    assert broker.submitted() == (order.order_id, f"20261113-goflat-{held.symbol}")


def test_go_flat_names_a_line_whose_market_is_shut_and_still_sells_the_open_ones(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    us = next(x for x in TRADED if x.venue == "US")
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (FRI, MON))
    broker = Pretend({LINE: bars, us: bars}, {})
    held = {LINE.symbol: 10, us.symbol: 5}
    monkeypatch.setattr(book, "positions", lambda _root: held)
    sent: list[str] = []

    def record(_root: Path, _broker: Broker, order: Order | Sale, _room: Settings) -> book.Sent:
        sent.append(order.line.symbol)
        raise placing.Unprotected(f"{order.order_id}: sold")

    monkeypatch.setattr(book, "send", record)
    (tmp_path / goflat.FLAG).touch()
    said = goflat.step(tmp_path, broker, ROOM, datetime(2026, 11, 12, 17, 0, tzinfo=UTC))
    assert sent == [us.symbol]
    assert any(f"{LINE.symbol}: 10 shares held on London" in words for words in said)
    assert not any(LINE.symbol in words and "goflat" in words for words in said)


@pytest.mark.parametrize(("refused", "inc"), [(False, 0), (True, 0), (True, 5)])
def test_go_flat_sells_each_sides_shares_as_that_sides_own_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, refused: bool, inc: int
) -> None:
    """The desk holds ten and the zoo one of a line: each is sold as its own side's order, the
    zoo's still under its own name a step later when its first sale was refused."""
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (FRI, MON))
    broker, send = Pretend({LINE: bars}, {}), book.send
    broker.open(FRI)
    for rule, shares in (("test", 10), ("zoo_flip", 1), ("inc_flip", inc))[: 3 if inc else 2]:
        oid = f"{FRI:%Y%m%d}-{rule}-{LINE.symbol}"
        send(tmp_path, broker, Order(oid, LINE, shares, Decimal(50), Decimal(1), Decimal(45)), ROOM)
    broker.open(MON)

    def once(root: Path, broker: Broker, order: Order | Sale, room: Settings) -> book.Sent:
        nonlocal refused
        if refused and "zoo_" in order.order_id:
            refused = False
            raise placing.Unprotected(f"{order.order_id}: not sent")
        return send(root, broker, order, room)

    monkeypatch.setattr(book, "send", once)
    (tmp_path / goflat.FLAG).touch()
    goflat.step(tmp_path, broker, ROOM, NOON)
    goflat.step(tmp_path, broker, ROOM, NOON)

    assert book.positions(tmp_path) == {}
    sold = {f.order_id: f.quantity for f in book.fills(tmp_path) if f.quantity < 0}
    theirs = {f"20261113-inc_goflat-{LINE.symbol}": -inc} if inc else {}
    ours = {f"20261113-goflat-{LINE.symbol}": -10, f"20261113-zoo_goflat-{LINE.symbol}": -1}
    assert sold == ours | theirs


def test_go_flat_sells_the_shares_a_part_filled_sale_left_until_none_is_held(
    tmp_path: Path,
) -> None:
    """The broker part-fills go flat's sale twice: each later step sells what is left under an
    order of its own, until the line is flat, and never more than was held."""
    room, noon = Settings(Decimal(100_000)), datetime(2026, 11, 16, 12, 5, tzinfo=UTC)
    fri, mon = date(2026, 11, 13), date(2026, 11, 16)
    line = next(x for x in LINES if x.venue == "LSE" and x.currency == "GBP")
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (fri, mon))
    broker = Pretend({line: bars}, {})
    broker.open(fri)
    buy = Order(f"{fri:%Y%m%d}-test-{line.symbol}", line, 10, Decimal(50), Decimal(1), Decimal(45))
    book.send(tmp_path, broker, buy, room)
    broker.open(mon)
    (tmp_path / goflat.FLAG).touch()

    for fault in (Fault.PARTIAL, Fault.PARTIAL, None, None):
        if fault is not None:
            broker._faults[line.symbol] = fault
        goflat.step(tmp_path, broker, room, noon)

    sales = [f for f in book.fills(tmp_path) if f.quantity < 0]
    assert book.positions(tmp_path) == {}
    assert sum(f.quantity for f in sales) == -10
    assert len({f.order_id for f in sales}) == len(sales) == 3


def test_go_flat_names_a_line_the_broker_is_silent_on_and_still_sells_the_rest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One silent line is named and every other line is sold on the same step; a broker silent on
    everything is asked about two lines only, each line is named, and all go once it answers."""
    room, noon = Settings(Decimal(100_000)), datetime(2026, 11, 16, 12, 5, tzinfo=UTC)
    fri, mon = date(2026, 11, 13), date(2026, 11, 16)
    three = [x for x in TRADED if x.venue == "LSE" and x.currency == "GBP"][:3]
    names = sorted(x.symbol for x in three)
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (fri, mon))
    send, deaf, unanswered = book.send, set[str](), list[str]()

    def silent(root: Path, broker: Broker, order: Order | Sale, room: Settings) -> book.Sent:
        """The send path as go flat meets it when the broker never answers, nothing sent yet."""
        if order.line.symbol in deaf:
            unanswered.append(order.line.symbol)
            raise TimeoutError("the broker did not answer")
        return send(root, broker, order, room)

    monkeypatch.setattr(book, "send", silent)
    for quiet, asked in ((names[:1], 1), (names, 2)):
        root = tmp_path / str(asked)
        root.mkdir()
        broker = Pretend(dict.fromkeys(three, bars), {})
        broker.open(fri)
        for x in three:
            oid = f"{fri:%Y%m%d}-t-{x.symbol}"
            send(root, broker, Order(oid, x, 10, Decimal(50), Decimal(1), Decimal(45)), room)
        broker.open(mon)
        deaf.update(quiet)
        unanswered.clear()
        (root / goflat.FLAG).touch()

        said = goflat.step(root, broker, room, noon)
        assert sorted(book.positions(root)) == quiet
        assert all(any(name in words for words in said) for name in names)
        assert len(unanswered) == asked

        deaf.clear()
        goflat.step(root, broker, room, noon)
        assert book.positions(root) == {}


class Left(Pretend):
    """A pretend broker still holding seven AAPL, under a stop of the desk's own for them."""

    def holdings(self) -> tuple[tuple[str, int], ...]:
        """Seven shares the desk's book does not hold."""
        return (("AAPL", 7),)

    def stops(self) -> tuple[tuple[str, int], ...]:
        """The desk's own stop for them."""
        return (("AAPL", 7),)


class Mute(Pretend):
    """A pretend broker that never answers what it holds."""

    def holdings(self) -> tuple[tuple[str, int], ...]:
        """Silent."""
        raise TimeoutError("holdings")


def test_go_flat_says_flat_once_or_names_what_the_broker_still_holds(tmp_path: Path) -> None:
    """With the book empty the step asks the broker: flat is said once for the halt; anything
    the broker still holds is named by line and shares at each step, never flat, nothing sent."""
    flat, left, mute = tmp_path / "flat", tmp_path / "left", tmp_path / "mute"
    for root in (flat, left, mute):
        root.mkdir()
        (root / goflat.FLAG).touch()
    empty = Pretend({}, {})
    said = goflat.step(flat, empty, ROOM, NOON)
    assert len(said) == 1 and "flat" in said[0].lower(), f"no word that the account is flat: {said}"
    assert goflat.step(flat, empty, ROOM, NOON) == [], "flat said twice for one halt"
    holding = Left({}, {})
    for _ in range(2):  # asked again at the next step, and named again
        said = goflat.step(left, holding, ROOM, NOON)
        assert any("AAPL" in s and "7" in s for s in said), f"the 7 AAPL left unnamed: {said}"
        assert not any(s.lower().endswith("flat") for s in said), said
        said = goflat.step(mute, Mute({}, {}), ROOM, NOON)  # a silent broker is never flat
        assert len(said) == 1 and "silent" in said[0] and "is flat" not in said[0], said
    assert holding.submitted() == (), "go flat sent an order for what the book does not hold"
