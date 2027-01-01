"""The day's standing against the loss and order-rate limits, given to the gate on the send path."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest
from test_balanced import quiet
from test_running import MON as RUN
from test_running import _desk

from desk import (
    bar_rounds,
    book,
    book_parts2,
    clearance,
    command,
    day,
    day_money,
    day_parts,
    gateway,
    goflat,
    halt,
    history,
    intraday,
    keeper,
    lines,
    listing,
    live,
    messenger,
    orders,
    paper,
    risk,
    rounds,
    running,
    running_notes,
    strategy,
    venues,
    watch,
)
from desk.broker import Fault, Fill, Pretend, Report
from desk.halt import Blocker, Stopped
from desk.lines import LINES, YARDSTICK, Line
from desk.orders import Charges, Order, Sale, Settings
from desk.risk import Standing
from desk.spans import Timed
from desk.store import Bar

ROOM = Settings(Decimal(10_000), lines=orders.REAL_MONEY_LINES)
MON, TUE, A = date(2025, 11, 10), date(2025, 11, 11), Line("A", "LSE", "GBP", 1)
BARS = {
    A: tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 10**7) for d in (MON, TUE))
}


def _rec(d: date, profit: int | str, **kw: Any) -> day.Record:
    free = Charges(*[Decimal(0)] * 5)
    return day.Record(d, Decimal(profit), free, Decimal(0), (), Decimal(0), 0, **kw)


def _keep(root: Path, *records: day.Record) -> None:
    book._write(root / day.RECORDS, [day.HEADER, *(day._row(r) for r in records)])


def test_a_lost_day_is_the_standing_that_makes_the_send_path_refuse_a_buy(tmp_path: Path) -> None:
    _keep(tmp_path, _rec(MON, -500))
    standing = day.standing(tmp_path, TUE)
    assert standing == Standing(Decimal(500), Decimal(500), 0, Decimal(500))
    broker, order = Pretend(BARS, {}), Order("o-1", A, 1, *map(Decimal, (50, 1, 45)))
    broker.open(TUE)
    try:
        book.send(tmp_path, broker, order, Settings(Decimal(10_000)), None, standing)
    except Stopped as stopped:
        assert stopped.blocker is Blocker.GATE and "day-loss limit" in str(stopped)
    else:
        raise AssertionError("a buy past the day's loss limit was sent")


def test_a_loss_carries_its_date_so_fridays_never_refuses_mondays_buy(tmp_path: Path) -> None:
    fri, wed, xmas = date(2025, 11, 7), date(2025, 11, 12), date(2025, 12, 24)
    _keep(tmp_path, _rec(fri, -500))
    assert day.standing(tmp_path, MON).day_loss == 0  # Friday's loss is last week's
    _keep(tmp_path, _rec(fri, -500), _rec(MON, -500))
    assert [day.standing(tmp_path, d).day_loss for d in (MON, TUE, wed)] == [500, 500, 0]
    assert day.standing(tmp_path, wed).week_loss == 500  # no Tuesday record: Monday's is no 'last'
    _keep(tmp_path, _rec(xmas, -500))  # then every venue shut on the 25th
    assert day.standing(tmp_path, date(2025, 12, 26)).day_loss == 500


def test_a_held_leveraged_lines_exposure_is_at_its_leverage_and_caps_the_next_buy(
    tmp_path: Path,
) -> None:
    three = Line("T", "LSE", "GBP", 3, underlying="idx")
    bars = {three: BARS[A]}
    broker = Pretend({**bars}, {})
    broker.open(TUE)
    settings = Settings(Decimal(10_000))
    book.send(tmp_path, broker, Order("o-1", three, 10, *map(Decimal, (51, 1, 45))), settings)
    pounds = day_money.exposure(tmp_path, bars, {"GBP": Decimal(1)})
    assert pounds == {"idx": Decimal(10 * 51 * 3)}, "shares x close x rate x leverage"
    other = Order(
        "o-2", Line("U", "LSE", "GBP", 1, underlying="idx"), 20, *map(Decimal, (51, 1, 45))
    )
    try:
        book.send(tmp_path, broker, other, settings, None, None, {"idx": Decimal(3_500)})
    except Stopped as stopped:
        assert stopped.blocker is Blocker.GATE and "idx exposure" in str(stopped)
    else:
        raise AssertionError("a buy past the underlying's cap was sent")


def test_a_day_that_opens_past_a_loss_limit_tells_him_once_a_drawdown_alert(tmp_path: Path) -> None:
    _keep(tmp_path, _rec(MON, -500))
    told: list[tuple[str, str]] = []
    for _ in range(2):
        day._alert(tmp_path, TUE, Settings(Decimal(10_000)), lambda n, w: told.append((n, w)))
    assert [n for n, _ in told] == ["drawdown 2025-11-11"] * 2 and "DRAWDOWN ALERT" in told[0][1]


def test_a_fall_to_the_gates_limit_from_the_highest_point_tells_him_and_a_smaller_one_does_not(
    tmp_path: Path,
) -> None:
    told: list[tuple[str, str]] = []
    for profit in (2_000, -1_499, -1):
        old = day.records(tmp_path)
        _keep(tmp_path, *old, _rec(MON + timedelta(len(old)), profit))
        day._peak_fall(tmp_path, TUE, Settings(Decimal(10_000)), lambda n, w: told.append((n, w)))
    assert [w[:28] for _, w in told] == ["DRAWDOWN HALT: £1500 below i"]


def test_a_book_a_quarter_below_its_high_raises_go_flat_and_a_pound_less_does_not(
    tmp_path: Path,
) -> None:
    from desk import goflat

    told: list[tuple[str, str]] = []
    _keep(tmp_path, _rec(MON, 2_000), _rec(TUE, -2_499))
    day._peak_fall(tmp_path, TUE, Settings(Decimal(10_000)), lambda n, w: told.append((n, w)))
    assert not (tmp_path / goflat.FLAG).exists()
    _keep(tmp_path, _rec(MON, 2_000), _rec(TUE, -2_500))
    day._peak_fall(tmp_path, TUE, Settings(Decimal(10_000)), lambda n, w: told.append((n, w)))
    assert (tmp_path / goflat.FLAG).exists()
    assert any("whole-book sale" in w for _, w in told)
    (tmp_path / goflat.FLAG).unlink()
    day._peak_fall(tmp_path, TUE, Settings(Decimal(10_000)), None)
    assert (tmp_path / goflat.FLAG).exists(), "raised though nobody is told"


def test_the_zoos_standing_has_a_fall_of_zero_beside_a_desk_book_past_its_limit(
    tmp_path: Path,
) -> None:
    _keep(tmp_path, _rec(MON, 2_000), _rec(TUE, -1_600))
    assert day.standing(tmp_path, TUE, zoo=True).fall == 0
    desk = day.standing(tmp_path, TUE)
    assert desk.fall == 1_600 and risk.fall_limit(desk, Decimal(10_000), Decimal("0.15"))
    wed, release = TUE + timedelta(1), tmp_path / day_parts.FALL_RELEASE
    release.write_text(f"{wed}\n", "utf-8")
    assert [day.standing(tmp_path, d).fall for d in (TUE, wed)] == [1_600, 0]
    _keep(tmp_path, *day.records(tmp_path), _rec(wed, -100))
    again = day.standing(tmp_path, wed)
    assert again.fall == 100 and risk.fall_limit(again, Decimal(100), Decimal(1)) is not None
    release.write_text("soon", "utf-8")
    with pytest.raises(ValueError, match="fall_release.txt"):
        day.standing(tmp_path, wed)


def test_a_buy_that_moves_with_a_held_line_is_refused_and_one_that_does_not_goes(
    tmp_path: Path,
) -> None:
    days = [date(2025, 9, 1) + timedelta(days=i) for i in range(30)]
    wiggle = [Decimal(100 + (i * 7) % 5 + i % 3) for i in range(30)]
    other = [Decimal(100 + (i * 11) % 7 - i % 2) for i in range(30)]

    def line(symbol: str, closes: list[Decimal]) -> tuple[Line, tuple[Bar, ...]]:
        return Line(symbol, "LSE", "GBP", 1), tuple(
            Bar(d, c, c, c, c, 10**7) for d, c in zip(days, closes, strict=True)
        )

    held, twin, apart = line("H", wiggle), line("T", [c * 2 for c in wiggle]), line("P", other)
    archive = dict([held, twin, apart])
    broker = Pretend(archive, {})
    broker.open(days[-1])
    book.send(tmp_path, broker, Order("o-1", held[0], 1, *map(Decimal, (100, 1, 90))), ROOM)
    moves = orders.moves({"H"}, archive, "T")
    assert set(moves) == {"H", "T"} and orders.moves({"H"}, archive, "P").keys() == {"H", "P"}
    try:
        book.send(
            tmp_path,
            broker,
            Order("o-2", twin[0], 1, *map(Decimal, (100, 1, 90))),
            ROOM,
            None,
            None,
            None,
            moves,
        )
    except Stopped as stopped:
        assert stopped.blocker is Blocker.GATE and "correlated 1.00 with held H" in str(stopped)
    else:
        raise AssertionError("a buy moving with a held line was sent")
    sent = book.send(
        tmp_path,
        broker,
        Order("o-3", apart[0], 1, *map(Decimal, (100, 1, 90))),
        ROOM,
        None,
        None,
        None,
        orders.moves({"H"}, archive, "P"),
    )
    assert sent.filled == 1


def test_the_currency_apart_from_trading_is_told_once_a_trade_has_closed(tmp_path: Path) -> None:
    dollar, told = Line("U", "US", "USD", 1), list[tuple[str, str]]()
    broker = Pretend({dollar: BARS[A]}, {})
    for on, rate in ((MON, "0.8"), (TUE, "0.75")):
        broker.open(on)
        book.record_rates(tmp_path, on, {"GBP": Decimal(1), "USD": Decimal(rate)})
        if on == MON:
            book.send(
                tmp_path, broker, Order("o-2", dollar, 10, *map(Decimal, (50, 0.8, 45))), ROOM
            )
    day._currency(tmp_path, {dollar: BARS[A]}, TUE, lambda n, w: told.append((n, w)))
    assert [n for n, _ in told] == ["currency 2025-11-11"] and "£-25.50 on open holdings" in told[
        0
    ][1]
    told.clear()
    book.send(tmp_path, broker, orders.Sale("s-2", dollar, 10), ROOM)
    day._currency(tmp_path, {dollar: BARS[A]}, TUE, lambda n, w: told.append((n, w)))
    assert [n for n, _ in told] == ["currency 2025-11-11"] and "£-25" in told[0][1]


def test_the_interest_on_idle_cash_is_worked_at_the_kept_bank_rate_and_none_kept_is_said(
    tmp_path: Path,
) -> None:
    """RB-521: idle cash earns the Bank Rate kept with its date, never a typed 4%; at 2% the
    interest is half the 4% figure (2.18 there), and with no reading kept no pounds are told."""
    told, broker = list[tuple[str, str]](), Pretend(BARS, {})
    day._interest(tmp_path, BARS, TUE, ROOM, lambda n, w: told.append((n, w)))
    assert told == []
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    book.send(tmp_path, broker, Order("o-4", A, 1, *map(Decimal, (50, 1, 45))), ROOM)
    day._interest(tmp_path, BARS, TUE, ROOM, lambda n, w: told.append((n, w)))
    assert [n for n, _ in told] == ["interest 2025-11-11"]
    assert "£" not in told[0][1] and "Bank Rate" in told[0][1]
    told.clear()
    (tmp_path / "bank-rate.txt").write_text("2025-11-03 2.00\n2025-11-12 9.00\n", encoding="utf-8")
    day._interest(tmp_path, BARS, TUE, ROOM, lambda n, w: told.append((n, w)))
    assert [n for n, _ in told] == ["interest 2025-11-11"]
    words = told[0][1]
    assert "£1.09" in words and "Bank Rate" in words and "2025-11-03" in words


def test_a_desk_side_that_could_not_open_never_reads_as_no_loss(tmp_path: Path) -> None:
    """A record with the whole loss but no desk side counts it less the zoo's, never 0."""
    args = Charges(*[Decimal(0)] * 5), Decimal(0), (), Decimal(0), 0, (), 0, None
    lost = day.Record(MON, Decimal(-200), *args, zoo=Decimal(-5))
    book._write(tmp_path / day.RECORDS, [day.HEADER, day._row(lost)])
    assert day.standing(tmp_path, MON).day_loss == 195
    assert day.standing(tmp_path, MON, zoo=True).day_loss == 5


def test_currency_and_interest_are_read_back_unchanged_and_older_files_still_read(
    tmp_path: Path,
) -> None:
    kept = _rec(MON, 5)
    both = replace(_rec(TUE, 7), currency=Decimal("1.50"), interest=Decimal("0.25"))
    _keep(tmp_path, kept, both)
    assert day.records(tmp_path) == (kept, both)
    fx, row = len(day_parts.MONEY) - len(day_parts.FX), day._row(kept)  #: written before FX
    rows: list[Sequence[object]] = [day_parts.BEFORE_FX, [*row[:fx], *row[day_parts.HALTS_AT :]]]
    book._write(tmp_path / day.RECORDS, rows)
    assert day.records(tmp_path) == (kept,)


def test_the_zoo_stands_apart_so_neither_spends_the_others_losses_or_new_lines(
    tmp_path: Path,
) -> None:
    bars, zoo = {YARDSTICK: BARS[A]}, "20251110-zoo_flip-VUAG-0800"
    broker = Pretend(bars, {})
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    book.send(tmp_path, broker, Order(f"{zoo}B", YARDSTICK, 1, *map(Decimal, (50, 1, 45))), ROOM)
    assert (day.standing(tmp_path, MON).new_lines, day.standing(tmp_path, MON, True).new_lines) == (
        0,
        1,
    )
    book.send(tmp_path, broker, orders.Sale(f"{zoo}S", YARDSTICK, 1), ROOM)
    _keep(tmp_path, _rec(MON, -300))
    ours, theirs = day.standing(tmp_path, TUE), day.standing(tmp_path, TUE, True)
    assert theirs.day_loss > 0 and ours.day_loss + theirs.day_loss == 300  # one record, split
    held = replace(_rec(MON, 0), profit=None, mismatches=("A",))
    _keep(tmp_path, held, _rec(TUE, -300, zoo=Decimal(-50)))
    wed = date(2025, 11, 12)
    assert day.standing(tmp_path, wed, True).week_loss == 50


def test_the_zoos_holdings_never_fill_the_desks_five_nor_the_desks_the_zoos(tmp_path: Path) -> None:
    lines = [Line(s, "LSE", "GBP", 1) for s in "ABCDEFGHIJ"]
    broker = Pretend({line: BARS[A] for line in lines}, {})
    broker.open(MON)

    def buy(oid: str, line: Line) -> int:
        return book.send(
            tmp_path, broker, Order(oid, line, 1, *map(Decimal, (50, 1, 45))), ROOM
        ).filled

    assert [buy(f"20251110-zoo_x-{ln.symbol}-0800B", ln) for ln in lines[:5]] == [1] * 5
    assert buy("20251110-trend-F", lines[5]) == 1  # the zoo's five leave the desk its own
    assert [buy(f"20251110-d{n}-{ln.symbol}", ln) for n, ln in enumerate(lines[6:9])] == [1] * 3
    with pytest.raises(Stopped, match="5 holdings already"):  # the zoo has five: its sixth goes not
        buy("20251110-zoo_x-J-0805B", lines[9])
    gone = book.send(tmp_path, broker, orders.Sale("20251110-goflat-A", lines[0], 1), ROOM)
    assert gone.filled == 1  # go flat, the second kill level, still sells the zoo's shares


class _In:
    """Always in the market."""

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return True


class _Out:
    """Never in the market: what it holds, it sells."""

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return False


def test_the_daily_zoo_buys_one_share_a_rule_only_when_on_and_yields_the_desks_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert len(intraday.ZOO_DAILY) == 26 and all(
        n.startswith(orders.ZOO) for n in intraday.ZOO_DAILY
    )
    wed, a, b = date(2025, 11, 12), YARDSTICK, next(ln for ln in LINES if ln.symbol == "ISF")
    bars = {ln: tuple(replace(BARS[A][0], day=d) for d in (MON, TUE, wed)) for ln in (a, b)}
    broker, rates = Pretend(bars, {}), {"GBP": Decimal(1)}

    def upto(on: date) -> dict[Line, tuple[Bar, ...]]:  # the bars saved before the day
        return {a: tuple(bar for bar in bars[a] if bar.day < on)}

    monkeypatch.setattr(strategy, "STRATEGIES", {})
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (a,))
    broker.open(TUE)
    day.trade(tmp_path, upto(TUE), broker, ROOM, TUE, rates)
    assert book.positions(tmp_path) == {}  # the switch off: the zoo sends nothing
    day.trade(tmp_path, upto(TUE), broker, ROOM, TUE, rates, zoo=True)
    assert book.positions(tmp_path) == {"VUAG": 1}  # on: one share, under its own allowance
    assert (day.standing(tmp_path, TUE).new_lines, day.standing(tmp_path, TUE, True).new_lines) == (
        0,
        1,
    )
    book.send(
        tmp_path,
        broker,
        Order("20251111-desk_in-ISF", b, 1, *map(Decimal, (50, 1, 45))),
        replace(ROOM, lines=1),  # the zoo's line fills none of the desk's holdings
    )
    monkeypatch.setattr(strategy, "STRATEGIES", {"desk_in": _In})
    broker.open(wed)
    quiet(tmp_path, wed)
    sessions, place = list[date | None](), broker.place

    def placed(order: Order | orders.Sale) -> Report:  # the session each order is dated
        sessions.append(order.session)
        return place(order)

    monkeypatch.setattr(broker, "place", placed)
    day.trade(tmp_path, upto(wed), broker, ROOM, wed, rates, zoo=True)
    assert set(sessions) == {TUE}  # dated the session it was decided on, as the paper door demands
    assert book.positions(tmp_path)["VUAG"] > 1  # the zoo yielded the line the desk's rule bought
    assert [f.order_id.split("-")[1] for f in book.fills(tmp_path) if f.day == wed] == [
        "zoo_in",
        "desk_in",
    ]
    yielded = next(f.order_id for f in book.fills(tmp_path) if f.day == wed and f.quantity < 0)
    story = (tmp_path / book.STORY).read_text(encoding="utf-8")  # bounded: one test's few lines
    assert story.count(yielded) == 4  # the yield intended and chained, then the zoo's own buy


def test_the_days_zoo_buys_are_sized_on_their_own_sides_holdings_with_the_desk_holding_five(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pins #2105: the desk already holds 5 lines (its limit), yet each zoo buy of the day's
    round fills one share, as the zoo is sized on the zoo's holdings alone (book.side)."""
    lines = [ln for ln in LINES if ln.retail and ln.leverage == 1 and ln.isa][:8]
    bars = {ln: BARS[A] for ln in lines}
    broker = Pretend(bars, {})
    broker.open(MON)
    for ln in lines[:5]:
        sent = book.send(
            tmp_path,
            broker,
            Order(f"20251110-desk-{ln.symbol}", ln, 1, *map(Decimal, (50, 1, 45))),
            ROOM,
        )
        assert sent.filled == 1
    assert len(book.positions(tmp_path)) == orders.HOLDINGS
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: tuple(lines[5:]))
    first, rates = {ln: (BARS[A][0],) for ln in lines}, {ln.currency: Decimal(1) for ln in lines}
    broker.open(TUE)
    answers = day.trade(tmp_path, first, broker, ROOM, TUE, rates, zoo=True)
    assert {(a.order_id.split("-")[-1], a.filled, a.blocker) for a in answers} == {
        (ln.symbol, 1, None) for ln in lines[5:]
    }
    assert len(book.positions(tmp_path)) == 8  # five of the desk's and three of the zoo's


def test_a_zoo_share_over_a_fifth_of_its_pounds_is_bought_while_the_zoos_total_fits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """23 Nov: 36 zoo buys (AAPL, TSLA, NVDA) refused 'one share costs more than the room of 200
    pounds'; a share costing 1,300 is bought now, and the fourth would take the zoo past 5,000."""
    lines = [ln for ln in LINES if ln.retail and ln.leverage == 1 and ln.isa][:4]
    dear = tuple(
        Bar(d, Decimal(1300), Decimal(1301), Decimal(1299), Decimal(1300), 10**7)
        for d in (MON, TUE)
    )
    broker = Pretend({ln: dear for ln in lines}, {})
    broker.open(TUE)
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: tuple(lines))
    rates = {ln.currency: Decimal(1) for ln in lines}
    answers = day.trade(
        tmp_path, {ln: dear[:1] for ln in lines}, broker, ROOM, TUE, rates, zoo=True
    )
    assert sorted(a.filled for a in answers) == [0, 1, 1, 1]
    over = next(a for a in answers if a.filled == 0)
    assert "the zoo would hold 52" in str(over.reason) and over.blocker is Blocker.GATE


def test_a_round_sends_only_what_the_steps_time_allows_and_carries_the_rest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One cap over the whole round (R-RUNNER-456): strangers, the desk's sales, the zoo's yields,
    the desk's buys, then the zoo's, ask the broker for paper.MAX_ORDERS in all; an order the
    broker refused or part-filled takes a slot; a buy refused before the send (a killed rule) or
    inside book.send (the day's new lines) takes none; every order past the cap is decided,
    chained in the story and on the morning's list as CARRIED."""
    lines = [ln for ln in LINES if ln.retail and ln.leverage == 1 and ln.isa][:20]
    cheap = replace(BARS[A][0], open=Decimal(5), high=Decimal(5), low=Decimal(5), close=Decimal(5))
    bars = {ln: tuple(replace(cheap, day=d) for d in (MON, TUE)) for ln in lines}
    monkeypatch.setattr(strategy, "STRATEGIES", {"desk_in": _In, "desk_out": _Out})
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In, "zoo_out": _Out})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: tuple(lines))
    room = replace(ROOM, lines=20)
    first, rates = {ln: (bars[ln][0],) for ln in lines}, {ln.currency: Decimal(1) for ln in lines}
    full, one = paper.MAX_ORDERS, replace(room, new_lines=1)  #: one new desk line, 19 refused
    none, no, rest = frozenset[str](), dict[str, Fault](), ("desk_in", "zoo_in")
    shy = {lines[0].symbol: Fault.REJECT, lines[1].symbol: Fault.PARTIAL}  #: asked, short
    held = ("desk_out", "zoo_in", "zoo_out")  #: a desk sale, a zoo yield, a zoo sale, 2 strangers
    runs = (
        (frozenset({"desk_in"}), room, full, no, (), {"zoo_in"}),
        (none, one, full, no, (), {"zoo_in"}),
        (none, room, 3, shy, (), set(rest)),
        (none, room, 1, no, held, {"stranger", *held, *rest}),
    )
    for n, (killed, room, cap, faults, seeded, rules) in enumerate(runs):
        root, broker = tmp_path / str(n), Pretend(bars, faults)
        monkeypatch.setattr(paper, "MAX_ORDERS", cap)
        broker.open(MON)
        for rule, line in zip(seeded, lines[2:], strict=False):
            book.send(
                root,
                broker,
                Order(f"20251110-{rule}-{line.symbol}", line, 1, *map(Decimal, (5, 1, 4))),
                room,
            )
        for line in lines[-2:] if seeded else ():
            broker.inject(line.symbol, 1)
        broker.open(TUE)
        quiet(root, TUE)
        answers = day.trade(
            root, first, broker, room, TUE, rates, killed=killed, strangers=True, zoo=True
        )
        carried = {s.order_id for s in answers if s.blocker is Blocker.CARRIED}
        assert len(broker.submitted()) == len(seeded) + cap
        assert sum(s.blocker in (None, Blocker.BROKER) for s in answers) == cap
        assert {i.split("-")[1] for i in carried} == rules
        assert {c.order_id for c in book.chains(root) if c.blocker == "CARRIED"} == carried
        assert {b.order_id for b in halt.morning(root, TUE)[Blocker.CARRIED]} == carried


def test_a_monday_opens_free_of_fridays_loss_and_a_record_of_today_still_counts(
    tmp_path: Path,
) -> None:
    """London refused every buy on Mon 23 Nov for Friday's 386.17 pounds lost: a loss never
    crosses into a new week, as the week's own loss does not; within the week it stands."""
    lost = _rec(MON - timedelta(days=3), "-386.17")
    _keep(tmp_path, lost)
    assert day.standing(tmp_path, MON) == Standing(Decimal(0), Decimal(0), 0, Decimal("386.17"))
    today = replace(lost, day=MON, profit=Decimal(-300))
    _keep(tmp_path, lost, today)
    assert day.standing(tmp_path, MON) == Standing(Decimal(300), Decimal(300), 0, Decimal("686.17"))


def test_a_zoo_trade_still_open_and_its_costs_never_spend_the_desks_day_loss(
    tmp_path: Path,
) -> None:
    """Wed 2 Dec: the zoo's costs and buys still open (marked down) were charged to the desk, whose
    own buy was refused: the record carries the zoo's part, and standing reads it."""
    zoo, fall = (
        "20251110-zoo_flip-VUAG-0800",
        Bar(TUE, Decimal(50), Decimal(51), Decimal(40), Decimal(40), 10**7),
    )
    bars = {YARDSTICK: (replace(BARS[A][0], day=MON - timedelta(days=3)), *BARS[A][:1], fall)}
    broker = Pretend(bars, {})
    broker.open(MON)
    for on in (MON, TUE):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    book.send(tmp_path, broker, Order(f"{zoo}B", YARDSTICK, 1, *map(Decimal, (50, 1, 45))), ROOM)
    day.publish(tmp_path, bars, broker, ROOM, MON)
    tuesday = day.publish(tmp_path, bars, broker, ROOM, TUE)
    assert tuesday.profit is not None and tuesday.profit < 0 and tuesday.zoo == tuesday.profit
    assert day.standing(tmp_path, TUE).day_loss == 0
    assert day.standing(tmp_path, TUE, True).day_loss == -tuesday.profit


def _widened(monkeypatch: pytest.MonkeyPatch, line: Line) -> None:
    """The master with one more traded line, seen by every module that reads its list."""
    was = getattr(lines, "TRADED", LINES)
    for module in [m for m in list(sys.modules.values()) if getattr(m, "TRADED", None) is was]:
        monkeypatch.setattr(module, "TRADED", (*was, line))
    monkeypatch.setattr(lines, "TRADED", (*was, line), raising=False)
    polled = lines.POLLED_LINES  #: the keeper's polled lines: the master's traded ones first
    for module in [
        m for m in list(sys.modules.values()) if getattr(m, "POLLED_LINES", 0) is polled
    ]:
        monkeypatch.setattr(module, "POLLED_LINES", (*was, line, *polled[len(was) :]))


def test_a_fill_on_a_zoo_line_outside_the_desks_own_blinds_neither_the_gate_nor_go_flat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """O217 (the blind review of #2859): the zoo may trade a line the desk does not, so the gate's
    standing, go-flat, the evening message and the round owed again read the master's every
    traded line (lines.TRADED), never the desk's own alone."""
    zoox = Line("ZOOX", "LSE", "GBP", 1, isa=True, retail=True)
    _widened(monkeypatch, zoox)
    assert zoox in intraday.zoo_lines() and zoox not in LINES  # the zoo picks from the master
    broker, oid = Pretend({zoox: BARS[A]}, {}), "20251110-zoo_flip-ZOOX"
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    book.send(tmp_path, broker, Order(oid, zoox, 2, *map(Decimal, (50, 1, 45))), ROOM)
    book.send(tmp_path, broker, orders.Sale(f"{oid}-stop", zoox, 1), ROOM)  # its stop sells one
    assert day.standing(tmp_path, MON, True).new_lines == 1  # the gate reads the zoo's trip
    assert "ZOOX's stop filled: 1 sold" in messenger._stopped(tmp_path, MON)
    book._write(tmp_path / book.CANCELS, [["20251110-zoo_trend-ZOOX", MON.isoformat()]])
    now = venues.hours("LSE", MON).open + timedelta(minutes=30)
    running_notes._note(tmp_path, now, "orders LSE", "x")
    assert rounds._again(tmp_path, now, SimpleNamespace()) == {"LSE": {"ZOOX"}}  # type: ignore[arg-type]
    (tmp_path / goflat.FLAG).touch()
    broker.open(TUE)
    sold = goflat.step(tmp_path, broker, ROOM, venues.hours("LSE", TUE).open + timedelta(hours=1))
    assert sold == ["20251110-goflat-ZOOX: 1 of 1 shares sold"] and book.positions(tmp_path) == {}


class _Stops:
    """A broker with ZOOX's stop resting that keeps each symbol whose stop it is asked to move."""

    def __init__(self) -> None:
        self.moved: list[str] = []

    def sides(self) -> tuple[tuple[tuple[str, int], ...], ...]:
        """ZOOX's stop rests, on the zoo's side."""
        return (), (("ZOOX", 1),)

    def restop(self, symbol: str, *_: object) -> None:
        """Keep the symbol moved."""
        self.moved.append(symbol)


def _held_zoox(root: Path) -> tuple[running_notes.Desk, _Stops]:
    """A desk at root holding one share of ZOOX the zoo bought, and a broker resting its stop."""
    root.mkdir()
    book._record(root, [Fill("x", "20261116-zoo_flip-ZOOX", "ZOOX", 1, Decimal(50), MON)])
    return replace(_desk(root)[0], rules={"flip": object}), _Stops()  # type: ignore[dict-item]


def test_both_rounds_move_the_stop_of_a_zoo_line_outside_the_desks_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """O217 (the blind review of #2876): the daily round and the intraday round each move every
    held line's stop through restop on the master's list, a zoo line outside the desk's own too."""
    _widened(monkeypatch, Line("ZOOX", "LSE", "GBP", 1, isa=True, retail=True))
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    monkeypatch.setattr(bar_rounds, "_rule_round", lambda *_: ["a zoo order"])
    desk, broker = _held_zoox(tmp_path / "daily")
    rounds._round(desk, broker, "LSE", RUN)  # type: ignore[arg-type]
    assert broker.moved == ["ZOOX"]  # the daily round's stop move
    desk, broker = _held_zoox(tmp_path / "intraday")
    opened = venues.hours("LSE", RUN.date()).open + timedelta(minutes=5)
    bar_rounds._intraday(desk, broker, "LSE", opened, [])  # type: ignore[arg-type]
    assert broker.moved == ["ZOOX"]  # the intraday round's stop move


def test_a_zoo_holding_sold_by_go_flat_leaves_the_zoos_part_whole(tmp_path: Path) -> None:
    """Blind review of #2896: a sale answers to the owner of the shares it closes, not its own id,
    so go flat's sale of a zoo buy leaves no phantom holding to be marked day after day."""
    fall = Bar(TUE, Decimal(50), Decimal(51), Decimal(40), Decimal(40), 10**7)
    bars = {YARDSTICK: (replace(BARS[A][0], day=MON - timedelta(days=3)), *BARS[A][:1], fall)}
    broker = Pretend(bars, {})
    broker.open(MON)
    for on in (MON, TUE):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    buy = Order("20251110-zoo_flip-VUAG-0800B", YARDSTICK, 1, *map(Decimal, (50, 1, 45)))
    book.send(tmp_path, broker, buy, ROOM)
    flat = Sale("20251110-goflat-VUAG", YARDSTICK, 1, session=MON)
    book.send(tmp_path, broker, flat, ROOM)
    broker.cancel_stop("VUAG", zoo=True)
    day.publish(tmp_path, bars, broker, ROOM, MON)
    kept = day.publish(tmp_path, bars, broker, ROOM, TUE)
    assert kept.profit is not None and kept.zoo == kept.profit
    assert day.standing(tmp_path, TUE).day_loss == 0


def test_the_zoos_sale_is_priced_as_the_books_own_round_trip(tmp_path: Path) -> None:
    """A go-flat sale of the zoo's one share makes its side exactly the book's own round trip, its
    minimum fee and all (a line has one holder: day_send.refusal refuses a buy of another's)."""
    fall = Bar(TUE, Decimal(50), Decimal(51), Decimal(40), Decimal(40), 10**7)
    bars = {YARDSTICK: (replace(BARS[A][0], day=MON - timedelta(days=3)), *BARS[A][:1], fall)}
    broker = Pretend(bars, {})
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    buy = Order("20251110-zoo_flip-VUAG-0800B", YARDSTICK, 1, *map(Decimal, (50, 1, 45)))
    book.send(tmp_path, broker, buy, ROOM)
    book.send(tmp_path, broker, Sale("20251110-goflat-VUAG", YARDSTICK, 1, session=MON), ROOM)
    (trip,) = book.round_trips(tmp_path, bars)
    assert day_parts.side_profit(tmp_path, bars, MON, (), book.Side.ZOO)[0] == trip.profit


def _listings_asked(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, ...]]:
    """The symbols of each listing asked of the paper broker; it lists none."""
    asked: list[tuple[str, ...]] = []

    read: Any = lambda w, *_, **__: asked.__iadd__([tuple(x.symbol for x in w)]) and {}  # noqa: E731
    monkeypatch.setattr(listing, "read", read)
    return asked


def test_the_stand_in_for_the_listing_takes_every_argument_the_real_one_does() -> None:
    """DATA's one-minute limit reaches the listing: the real read's every argument is accepted."""
    with pytest.MonkeyPatch.context() as mp:
        assert _listings_asked(mp) == [] and listing.read([], Mock(), within=1.0) == {}


def _watch_stub(*_: Any, door: Any, **__: Any) -> watch.Look:
    """The crash watch's look: opens the broker's door, as the real one does, answers a Look."""
    door()
    return watch.Look(at=datetime(2025, 11, 9, 15, tzinfo=UTC), falls=(), unread={})


def test_the_watch_stub_is_a_real_look() -> None:
    """A step that names the unsent messages reads them off the look: the stub's value is a Look."""
    assert isinstance(seen := _watch_stub(door=Mock()), watch.Look) and seen.unsent == {}


def test_a_line_the_master_trades_beyond_the_desks_gets_bars_a_listing_and_a_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """O217: once the master (lines.TRADED) names a line beyond the desk's own, the keeper saves
    its daily bars, owes it a five-minute round and a roll-up and polls it; the day's price door
    reads it; the paper broker is asked its listing and its fills are collected; the day's check
    sets it against the account; and a day that holds it runs and publishes, no desk rule deciding
    on it (the zoo's rules alone trade it)."""
    zoox = Line("ZOOX", "LSE", "GBP", 1, isa=True, retail=True)
    _widened(monkeypatch, zoox)
    handed: dict[str, Sequence[Line]] = {}
    monkeypatch.setattr(
        keeper, "keep", lambda _h, _n, them=(), **_: handed.update(keep=them) or ([], [])
    )
    monkeypatch.setattr(keeper, "rolled", lambda _h, them, _n: handed.update(rolled=them) or [])
    sunday = datetime(2025, 11, 9, 15, tzinfo=UTC)
    (tmp_path / "data").mkdir()
    keeper.main(tmp_path / "data", sunday, broker=Mock())
    assert zoox in handed["keep"]
    assert handed["rolled"] == lines.TRADED  # the daily roll-up: the master's lines, no other
    assert "ZOOX: daily bars end None" in capsys.readouterr().err  # owed its daily bars
    asked: list[str] = []

    def minute(line: Line, when: datetime) -> tuple[Timed, ...]:
        asked.append(line.symbol)
        five = Decimal(5)
        return (Timed("1m", when - timedelta(minutes=1), five, five, five, five, 1),)

    for k in range(6):
        keeper.polled(tmp_path / "data", sunday + timedelta(days=1, minutes=5 * k), 5, minute)
    assert "ZOOX" in asked
    monkeypatch.setattr(keeper, "saved", Mock(return_value=({}, frozenset())))
    desk = command._desk(tmp_path / "desk", Mock(), tmp_path / "data")
    desk.held(TUE)
    assert zoox in keeper.saved.call_args.kwargs.get("lines", ())  # type: ignore[attr-defined]
    listed = _listings_asked(monkeypatch)
    monkeypatch.setattr(gateway, "known", lambda *_, **__: running.UNASKED)  # no round is owed
    monkeypatch.setattr(watch, "look", _watch_stub)
    monkeypatch.setattr(running, "_say", lambda *_: None)
    running.step(desk, sunday)  # the crash watch's broker
    history.priced(
        tmp_path / "history", sunday, {zoox: []}, paper.Door(history.CLIENT)
    )  # bar pulls
    with pytest.raises(ValueError, match="ZOOX is not a line"):  # listed nowhere, yet asked
        live._door(tmp_path / "live", Mock(), listing.kept, paper.Door(live.CLIENT))(zoox, sunday)
    against = Mock(return_value=())
    monkeypatch.setattr(clearance, "differences", against)
    monkeypatch.setattr(paper, "read", Mock())
    clearance.check(tmp_path / "check", sunday, paper.Door(paper.DESK))
    assert len(listed) == 4 and all("ZOOX" in symbols for symbols in listed), listed
    assert zoox in against.call_args.args[3]  # the day's check sets the account against it
    archive, rates = {YARDSTICK: BARS[A], zoox: BARS[A]}, {"GBP": Decimal(1), "USD": Decimal(1)}
    broker, root, decided = Pretend(archive, {}), tmp_path / "day", list[str]()
    broker.open(TUE)
    book.record_rates(root, TUE, rates)
    book.send(
        root, broker, Order("20251111-zoo_flip-ZOOX", zoox, 1, *map(Decimal, (50, 1, 45))), ROOM
    )
    decide = strategy.today

    def today(bars: dict[str, Sequence[Bar]], *args: Any, **kwargs: Any) -> Any:
        decided.extend(bars)
        return decide(bars, *args, **kwargs)

    monkeypatch.setattr(strategy, "today", today)
    record = day.run(root, archive, broker, ROOM, TUE, rates)
    assert decided and "ZOOX" not in decided  # the desk's rules decide on the desk's lines alone
    assert (
        record.mismatches == ()
        and record.profit is not None
        and book.positions(root) == {}  # the zoo's switch is off: its one share is sold
    )
    collect = Mock()
    monkeypatch.setattr(book, "collect", collect)
    running._collect(replace(desk, rates=lambda _: {"GBP": Decimal(1)}), Mock(), sunday)
    assert zoox in collect.call_args.args[2]  # its stop's gap past the loss limit is checked


def test_the_desks_own_rules_are_never_given_a_board_line_the_paper_account_may_trade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-396: EIMI, CMOD, IWDP and ERNS joined lines.TRADED for the zoo and a board ticket. Each
    has its bar today, and the step still hands the desk's own rules the desk's lines alone."""
    board = {line for line in lines.TRADED if line in lines.BOARD}
    assert {line.symbol for line in board} == {"EIMI", "CMOD", "IWDP", "ERNS"}
    archive = {line: BARS[A] for line in (YARDSTICK, *board)}
    given, decide = list[str](), strategy.today

    def today(bars: dict[str, Sequence[Bar]], *args: Any, **kwargs: Any) -> Any:
        given.extend(bars)
        return decide(bars, *args, **kwargs)

    monkeypatch.setattr(strategy, "today", today)
    broker, rates = Pretend(archive, {}), {"GBP": Decimal(1), "USD": Decimal(1)}
    broker.open(TUE)
    book.record_rates(tmp_path, TUE, rates)
    day.run(tmp_path, archive, broker, ROOM, TUE, rates)
    assert given and set(given) == {YARDSTICK.symbol}


def _kept_two_days(root: Path, zoo_close: int | None) -> None:
    """Monday: a desk buy, an INCUBATE buy, a zoo buy held and a zoo round trip. Tuesday: D falls 50
    pounds, INCUBATE's I 10 (no desk side), the zoo's one to zoo_close (None: no bar)."""
    inc, dk, zo, tr = (Line(s, "LSE", "GBP", 1) for s in "IDZT")

    def bar(on: date, low: int, close: int) -> Bar:
        return Bar(on, Decimal(50), Decimal(51), Decimal(low), Decimal(close), 9)

    def bars(tuesday: int | None) -> tuple[Bar, ...]:
        """Monday closes at 50; Tuesday at the close given, or has no bar."""
        mon = bar(MON, 49, 50)
        return (mon,) if tuesday is None else (mon, bar(TUE, min(tuesday, 49), tuesday))

    archive = {
        inc: bars(49),
        dk: bars(45),
        zo: bars(zoo_close),
        tr: bars(50),
        YARDSTICK: (bar(MON - timedelta(3), 49, 50), *bars(50)),
    }
    broker = Pretend(archive, {})
    book.record_rates(root, MON, {"GBP": Decimal(1)})
    book.record_rates(root, TUE, {"GBP": Decimal(1)})
    broker.open(MON)
    for order_id, line, size, stop in (
        ("20251110-trend-D", dk, 10, 25),  #: 250 pounds at risk, within 3% (money-heat-cap)
        ("20251110-inc_x-I", inc, 10, 5),
        ("20251110-zoo_x-Z-0800B", zo, 1, 5),
        ("20251110-zoo_x-T-0800B", tr, 1, 5),
    ):
        book.send(root, broker, Order(order_id, line, size, *map(Decimal, (50, 1, stop))), ROOM)
    book.send(root, broker, orders.Sale("20251110-zoo_x-T-0800S", tr, 1), ROOM)
    day.publish(root, archive, broker, ROOM, MON)
    broker.open(TUE)
    day.publish(root, archive, broker, ROOM, TUE)


@pytest.mark.parametrize("zoo_close", [10, None])
def test_a_mixed_day_with_a_refused_zoo_close_never_lowers_the_desks_own_loss(
    tmp_path: Path, zoo_close: int | None
) -> None:
    """Pins money-zoo-costs-apart: a mixed day (desk, INCUBATE and zoo fills, the zoo's close
    perhaps refused) leaves the desk's loss its own, 50 pounds, the incubated 10 in no side."""
    _kept_two_days(tmp_path, zoo_close)
    first, last = day.records(tmp_path)
    ours, theirs = (
        day.standing(tmp_path, TUE + timedelta(1)),
        day.standing(tmp_path, TUE + timedelta(1), True),
    )
    assert last.own == Decimal(-50) and ours.day_loss == 50, "the desk's line fell by 50"
    assert (
        first.own is not None and ours.week_loss == 50 - first.own
    ), "the week: Monday's own costs, Tuesday's fall"
    assert first.own_worth is not None and last.own_worth is not None
    assert last.own_worth - first.own_worth == last.own, "it opens from the worth its record kept"
    assert (last.zoo is None) == (zoo_close is None), "a zoo line owed its close withholds its side"
    assert last.profit == (
        None if zoo_close is None else last.own + (last.zoo or 0) - 10
    ), "sides add up, less the incubation's 10 beside them"
    assert theirs.day_loss == (0 if zoo_close is None else 40), "its open buy marked 40 down"


def test_a_sale_is_on_the_side_that_held_the_line_whatever_id_sells_it(tmp_path: Path) -> None:
    """Go flat sells a zoo line under the desk's id: its cash stays the zoo's, as its worth was."""
    broker = Pretend(BARS, {})
    broker.open(MON)
    book.send(
        tmp_path, broker, Order("20251110-zoo_x-A-0800B", A, 1, *map(Decimal, (50, 1, 5))), ROOM
    )
    book.send(tmp_path, broker, orders.Sale("20251110-goflat-A", A, 1), ROOM)
    assert [side for _, side in book.holders(tmp_path)] == [book.Side.ZOO] * 2


def test_shares_adopted_onto_a_held_zoo_line_stay_the_zoos(tmp_path: Path) -> None:
    """A stranger's shares bought onto a line the zoo holds never move it to the desk's side."""
    broker = Pretend(BARS, {})
    broker.open(MON)
    book.send(
        tmp_path, broker, Order("20251110-zoo_x-A-0800B", A, 1, *map(Decimal, (50, 1, 5))), ROOM
    )
    book_parts2.adopt(tmp_path, A, 4, Decimal(50), MON)
    assert [side for _, side in book.holders(tmp_path)] == [book.Side.ZOO] * 2


def test_a_bank_rate_change_inside_the_span_prices_each_stretch_at_its_own_rate(
    tmp_path: Path,
) -> None:
    """RB-521: MON at 4% and TUE at 2% is told as the sum of the two days, not both at 2%."""
    broker = Pretend(BARS, {})
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    book.send(tmp_path, broker, Order("o-4", A, 1, *map(Decimal, (50, 1, 45))), ROOM)
    lines, told = tuple(BARS), list[tuple[str, str]]()
    for text in ("2025-11-03 2.00\n", "2025-11-03 4.00\n2025-11-11 2.00\n"):
        (tmp_path / "bank-rate.txt").write_text(text, encoding="utf-8")
        told.clear()
        day._interest(tmp_path, BARS, TUE, ROOM, lambda n, w: told.append((n, w)))
        mixed = book.interest(tmp_path, lines, ROOM.capital, Decimal("0.04"), MON, MON)
        mixed += book.interest(tmp_path, lines, ROOM.capital, Decimal("0.02"), TUE, TUE)
        assert f"£{mixed:.2f}" in told[0][1] or text.startswith("2025-11-03 2")
    assert f"£{mixed:.2f}" in told[0][1] and "2.00% read 2025-11-11" in told[0][1]
