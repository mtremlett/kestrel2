"""day_zoo: the zoo's daily round buys, sells and yields on the zoo's own shares of a line, never
the desk's (zoo-own-side-sale, zoo-own-side)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, day, day_zoo, halt, intraday, restop
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import ZOO_DAY, Order, Settings
from desk.store import Bar
from desk.strategy import Action, Decision

MON, TUE, LINE = date(2025, 11, 10), date(2025, 11, 11), Line("A", "LSE", "GBP", 1)
P = Decimal(50)
BARS = {LINE: tuple(Bar(d, P, P, P, P, 10**7) for d in (MON, TUE))}


class _In:
    """Always in the market."""

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return True


class _Out:
    """Never in the market: what it holds, it sells."""

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return False


def test_a_zoo_sale_of_a_line_the_desk_holds_sells_only_the_zoos_share(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The desk holds ten of A and the zoo one: the zoo rule's own sale sells the zoo's one share
    (book.side), never all eleven held, the desk's ten and its stop untouched; and a desk rule's
    buy of A, refused as held already, never makes the zoo yield its share (zoo-own-side)."""
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_out": _Out})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (LINE,))
    monkeypatch.setattr(day_zoo, "POLLED_LINES", (LINE,))
    left = []
    for n in range(2):
        root, broker, sent = tmp_path / str(n), Pretend(BARS, {}), list[book.Sent]()
        broker.open(MON)
        for oid, shares, room in (("desk", 10, Settings(Decimal(10_000))), ("zoo_out", 1, ZOO_DAY)):
            order = Order(f"20251110-{oid}-A", LINE, shares, *map(Decimal, (50, 1, 45)))
            assert book.send(root, broker, order, room).filled == shares
        broker.open(TUE)
        if n == 0:  #: the zoo rule's own sale
            day_zoo._zoo(
                root,
                broker,
                TUE,
                None,
                {"A": LINE},
                BARS,
                {"GBP": Decimal(1)},
                sent,
                Decimal(10_000),
            )
        else:  #: a desk rule's buy of A, which the desk holds
            wanted = [Decision("desk", "A", TUE, Action.BUY)]
            day_zoo._yields(root, broker, ZOO_DAY, (TUE, None), wanted, BARS, sent)
        left.append(([(s.order_id, s.filled) for s in sent], book.positions(root), broker.sides()))
    assert left == [
        ([("20251111-zoo_out-A", 1)], {"A": 10}, ((("A", 10),), ())),
        ([], {"A": 11}, ((("A", 10),), (("A", 1),))),
    ]


def test_a_zoo_sale_of_its_share_beside_the_desks_leaves_the_desks_stop_on_its_own_shares_and_the_book_the_brokers(  # noqa: E501  # the card's named check
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """VHYG, 7 Dec: the desk holds 24 under its stop, the zoo 1 under its own; the zoo's sale
    cancels only the zoo's stop, the desk's 24 keep theirs, and the book names no line."""
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_out": _Out})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (LINE,))
    monkeypatch.setattr(day_zoo, "POLLED_LINES", (LINE,))
    broker, sent = Pretend(BARS, {}), list[book.Sent]()
    broker.open(MON)
    for oid, shares, room in (("desk", 24, Settings(Decimal(10_000))), ("zoo_out", 1, ZOO_DAY)):
        order = Order(f"20251110-{oid}-A", LINE, shares, *map(Decimal, (50, 1, 45)))
        assert book.send(tmp_path, broker, order, room).filled == shares
    broker.open(TUE)
    day_zoo._zoo(
        tmp_path, broker, TUE, None, {"A": LINE}, BARS, {"GBP": Decimal(1)}, sent, Decimal(10_000)
    )
    assert [(s.order_id, s.filled) for s in sent] == [("20251111-zoo_out-A", 1)]
    assert (book.positions(tmp_path), broker.sides()) == ({"A": 24}, ((("A", 24),), ()))
    assert book.reconcile(tmp_path, broker) == ()


def test_a_zoo_line_its_ledger_holds_short_gets_no_zoo_order_and_is_named_once_while_the_rest_trade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The zoo's A is short one share (two sales of one bought, 8 Dec): whatever its rules say,
    buy or sell, A gets no order and is named once, and the zoo's B buy still goes."""
    other = Line("B", "LSE", "GBP", 1)
    bars = {**BARS, other: BARS[LINE]}
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In, "zoo_out": _Out})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (LINE, other))
    monkeypatch.setattr(day_zoo, "POLLED_LINES", (LINE, other))
    rows = [("X1", 1), ("X2", -1), ("X3", -1)]
    ledger = "".join(f"{x},20251110-zoo_out-A,A,{q},50,2025-11-10\n" for x, q in rows)
    (tmp_path / book.LEDGER).write_text(",".join(book.COLUMNS) + "\n" + ledger, "utf-8")
    broker, sent = Pretend(bars, {}), list[book.Sent]()
    broker.open(TUE)
    rates, live = {"GBP": Decimal(1)}, {"A": P, "B": P}
    priced, _ = day._priced(
        tmp_path, [LINE, other], {"A": LINE, "B": other}, rates, TUE, bars, live
    )
    day_zoo._zoo(tmp_path, broker, TUE, None, priced, bars, rates, sent, Decimal(10_000))
    assert [(s.order_id, s.filled) for s in sent] == [("20251111-zoo_in-B", 1)]
    assert (set(day.short(tmp_path)), broker.sides()) == ({"A"}, ((), (("B", 1),)))
    named = [b.order_id for x in halt.morning(tmp_path, TUE).values() for b in x]
    assert named.count("A") == 1, "named once, on the list"


def test_a_zoo_buy_of_a_line_the_desk_holds_is_judged_on_the_zoos_own_holding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The desk holds ten of A: 'held already' for the zoo rule's buy reads the zoo's own shares,
    none, so it buys one share through the one gate (ZOO_DAY) and rests its own stop. Each side
    keeps its own holder and opening day (day._holders), so the desk's rule still holds A, and
    its sale sells its own ten alone, the zoo's one share and stop left."""
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (LINE,))
    monkeypatch.setattr(day_zoo, "POLLED_LINES", (LINE,))
    broker, sent, room, rates = (
        Pretend(BARS, {}),
        list[book.Sent](),
        Settings(P * 200),
        {"GBP": P / P},
    )
    broker.open(MON)
    desk = Order("20251110-desk-A", LINE, 10, *map(Decimal, (50, 1, 45)))
    assert book.send(tmp_path, broker, desk, room).filled == 10
    broker.open(TUE)
    day_zoo._zoo(tmp_path, broker, TUE, None, {"A": LINE}, BARS, rates, sent, Decimal(10_000))
    holders = [day._holders(tmp_path, side) for side in (book.Side.DESK, book.Side.ZOO)]
    newest = restop._newest(tmp_path)  #: each side's own stop moves by its own buy
    out = [Decision("desk", "A", TUE, Action.SELL)]
    day._orders(
        tmp_path, broker, room, TUE, None, frozenset(), out, {"A": LINE}, BARS, rates, sent, None
    )
    assert ([(s.order_id, s.filled) for s in sent], holders) == (
        [("20251111-zoo_in-A", 1), ("20251111-desk-A", 10)],
        [{"A": ("desk", MON)}, {"A": ("zoo_in", TUE)}],
    )
    assert newest == {"20251110-desk-A": ("A", 10, P, MON), "20251111-zoo_in-A": ("A", 1, P, TUE)}
    assert (book.positions(tmp_path), broker.sides()) == ({"A": 1}, ((), (("A", 1),)))


def test_the_zoos_pounds_price_its_lines_at_its_own_buy_never_the_desks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The zoo bought one A at 10, the desk one A after it at 500: the zoo's total counts its A at
    its own 10 pounds, never the desk's 500 (zoo-own-side), so its next buy, one B at 4,600, is
    within ZOO_DAY's 5,000 and sent."""
    a, b = LINE, Line("B", "LSE", "GBP", 1)
    prices = {(a, MON): 10, (a, TUE): 500, (b, MON): 4_600, (b, TUE): 4_600}
    bars = {
        ln: tuple(Bar(d, *(Decimal(p),) * 4, 10**7) for (at, d), p in prices.items() if at == ln)
        for ln in (a, b)
    }
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (a, b))
    monkeypatch.setattr(day_zoo, "POLLED_LINES", (a, b))
    broker, sent = Pretend(bars, {}), list[book.Sent]()
    for on, oid, price in ((MON, "20251110-zoo_in-A", 10), (TUE, "20251111-desk-A", 500)):
        broker.open(on)
        order = Order(oid, a, 1, *map(Decimal, (price, 1, price - 1)))
        assert book.send(tmp_path, broker, order, Settings(Decimal(10_000))).filled == 1
    rates = {"GBP": Decimal(1)}
    day_zoo._zoo(tmp_path, broker, TUE, None, {"B": b}, bars, rates, sent, Decimal(100_000))
    assert [(s.order_id, s.filled) for s in sent] == [("20251111-zoo_in-B", 1)]


def test_a_zoo_holding_of_a_line_off_the_zoos_list_still_counts_in_its_pounds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The zoo holds 99 A at 50 (4,950 pounds) and A has left zoo_lines: the next zoo buy, one B at
    100, is refused as over ZOO_DAY's pounds; unknown to the master, A is named."""
    b = Line("B", "LSE", "GBP", 1)
    bars = {**BARS, b: tuple(Bar(d, *(Decimal(100),) * 4, 10**7) for d in (MON, TUE))}
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (b,))
    broker = Pretend(bars, {})
    broker.open(MON)
    order = Order("20251110-zoo_in-A", LINE, 99, *map(Decimal, (50, 1, 45)))
    assert book.send(tmp_path, broker, order, ZOO_DAY).filled == 99
    broker.open(TUE)
    answers = []
    for master in ((LINE, b), (b,)):
        monkeypatch.setattr(day_zoo, "POLLED_LINES", master)
        sent = list[book.Sent]()
        day_zoo._zoo(
            tmp_path, broker, TUE, None, {"B": b}, bars, {"GBP": Decimal(1)}, sent, Decimal(10_000)
        )
        answers.append((sent[0].filled, sent[0].reason or ""))
    assert answers[0][0] == 0 and "over its" in answers[0][1]
    assert answers[1][0] == 0 and "master lacks A" in answers[1][1]


def test_a_zoo_switched_off_sells_what_it_holds_once_through_the_gate_and_then_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The desk holds ten of A and the zoo one, with its stop: with the zoo's switch off the next
    step sells the zoo's one share alone, once, through the gate, and the zoo's book reads flat;
    the step after sends nothing, and the desk's ten stay."""
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (LINE,))
    monkeypatch.setattr(day_zoo, "POLLED_LINES", (LINE,))
    broker, rates, off = Pretend(BARS, {}), {"GBP": Decimal(1)}, (None, ZOO_DAY, None)
    broker.open(MON)
    for oid, shares, room in (("desk", 10, Settings(Decimal(10_000))), ("zoo_in", 1, ZOO_DAY)):
        order = Order(f"20251110-{oid}-A", LINE, shares, *map(Decimal, (50, 1, 45)))
        assert book.send(tmp_path, broker, order, room).filled == shares
    broker.open(TUE)
    steps = []
    for _ in range(2):
        sent = list[book.Sent]()
        day._apart(False, (), tmp_path, broker, (TUE, None), {"A": LINE}, BARS, rates, sent, off)
        steps.append([(s.order_id, s.filled) for s in sent])
    assert steps == [[("20251111-zoo_down-A", 1)], []]
    assert book.side(tmp_path, book.positions(tmp_path), "20251111-zoo_in-A") == {}
    assert (book.positions(tmp_path), broker.sides()) == ({"A": 10}, ((("A", 10),), ()))


@pytest.mark.parametrize(("volume", "filled"), [(50, 1), (49, 0), (0, 0)])
def test_a_zoo_buy_over_one_per_cent_of_what_its_line_trades_is_refused_at_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, volume: int, filled: int
) -> None:
    """RB-388: its one share is 1% of 100 shares, here two days of 50; a line with no trade known
    is refused too."""
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (LINE,))
    monkeypatch.setattr(day_zoo, "POLLED_LINES", (LINE,))
    bars = {LINE: tuple(Bar(d, P, P, P, P, volume) for d in (MON, TUE))}
    broker, sent = Pretend(BARS, {}), list[book.Sent]()
    broker.open(TUE)
    day_zoo._zoo(
        tmp_path, broker, TUE, None, {"A": LINE}, bars, {"GBP": Decimal(1)}, sent, Decimal(10_000)
    )
    (one,) = sent
    assert (one.filled, "1% of the" in str(one.reason)) == (filled, not filled)
