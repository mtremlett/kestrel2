"""The day's one send: the round's one cap counts the orders that asked the broker."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, day_send, paper, trend
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import LINES
from desk.orders import Order, Settings
from desk.store import Bar


def test_one_order_answered_twice_in_a_round_spends_one_slot_of_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The zoo's yield sale and its rule's own sell carry one id; the second answer is the old
    fill, so a round of 2 slots holding that id twice still sends; two ids, or one id refused at
    the broker twice (each a real ask), carry the next."""
    line, mon = LINES[0], date(2025, 11, 10)
    five = Decimal(5)
    bar = Bar(mon, five, five, five, five, 10**7)
    monkeypatch.setattr(paper, "MAX_ORDERS", 2)
    once, other = book.Sent("z-zoo_in-A", 1, None), book.Sent("z-desk_in-B", 1, None)
    no = book.Sent("z-zoo_in-A", 0, "refused", Blocker.BROKER)
    rounds = (((once, once), None), ((once, other), Blocker.CARRIED), ((no, no), Blocker.CARRIED))
    for n, (round_, blocker) in enumerate(rounds):
        broker = Pretend({line: (bar,)}, {})
        broker.open(mon)
        order = Order(f"20251110-desk_in-{line.symbol}", line, 1, *map(Decimal, (5, 1, 4)))
        sent = day_send._send(
            tmp_path / str(n), broker, order, Settings(Decimal(10_000)), None, None, round_=round_
        )
        assert sent.blocker is blocker and len(broker.submitted()) == (blocker is None)


def test_a_link_lost_reading_the_fills_at_the_rounds_start_sends_nothing_and_lists_each_signal_under_the_broker(  # noqa: E501 (the card's check id)
    tmp_path: Path,
) -> None:
    """A 2110 on the round's first read of the fills sends no order, puts the buy on the
    morning's list under BROKER naming 2110, and the call returns, so the day goes on."""
    from test_day import ARCHIVE, DAYS, FIVE, Door

    from desk import day, halt
    from desk.broker import Disconnected

    broker, on = Pretend(ARCHIVE, {}), DAYS[21]
    broker.open(on)
    door, asked = Door(broker), []

    def blip() -> object:
        asked.append(1)
        raise Disconnected("the gateway says 2110")

    door.fills = blip  # type: ignore[assignment]
    before = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
    sent = day.trade(tmp_path, before, door, FIVE, on, {"GBP": Decimal(1)})
    listed = halt.morning(tmp_path, on)[Blocker.BROKER]
    assert sent == () and not broker.submitted() and len(asked) == 1
    assert listed and all("2110" in b.reason for b in listed)


def test_a_link_lost_looking_for_shares_the_desk_did_not_buy_names_it_and_the_rounds_orders_go(
    tmp_path: Path,
) -> None:
    """A 2110 on the broker's stops, read for strangers, sells none this round, lists
    `-strangers` under BROKER naming 2110, and the day's own buy is still sent."""
    from test_day import ARCHIVE, DAYS, FIVE, Door

    from desk import day, halt
    from desk.broker import Disconnected

    broker, on = Pretend(ARCHIVE, {}), DAYS[21]
    broker.open(on)
    door, asked = Door(broker), list[int]()

    def blip() -> object:
        if not asked:
            asked.append(1)
            raise Disconnected("the gateway says 2110")
        return broker.stops()

    door.stops = blip  # type: ignore[assignment]
    before = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
    day.trade(tmp_path, before, door, FIVE, on, {"GBP": Decimal(1)}, strangers=True)
    listed = halt.morning(tmp_path, on)[Blocker.BROKER]
    assert asked and broker.submitted()
    assert any("-strangers" in b.order_id and "2110" in b.reason for b in listed)


def test_the_one_refusal_refuses_a_buy_against_the_trend_or_market_filter(tmp_path: Path) -> None:
    """The trend and market filters sit in the one refusal, after the hand gates: a line under its
    own 200-day average, a venue index under its own, an index left empty, each said as a GATE;
    a line held already is told held first; above both, None."""
    line = LINES[0]
    index = trend.INDEX[line.venue]

    def bars(closes: list[int]) -> tuple[Bar, ...]:
        return tuple(
            Bar(date(2024, 1, 1), Decimal(c), Decimal(c), Decimal(c), Decimal(c), 1) for c in closes
        )

    up, down = bars(list(range(100, 300))), bars(list(range(300, 100, -1)))
    ask = day_send.refusal
    assert ask(tmp_path, "n", line, {}, up, {index: up}) is None
    own = ask(tmp_path, "n", line, {}, down, {index: up})
    assert own and own[1] is Blocker.GATE and "200-day average" in own[0]
    under = ask(tmp_path, "n", line, {}, up, {index: down})
    assert under and under[1] is Blocker.GATE and index in under[0]
    empty = ask(tmp_path, "n", line, {}, up, {index: ()})
    assert empty and "no fresh bars" in empty[0]
    held = ask(tmp_path, "n", line, {line.symbol: 5}, down, {index: down})
    assert held and held[1] is Blocker.HELD
