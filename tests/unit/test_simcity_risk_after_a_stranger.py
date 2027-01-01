"""simcity: a buy's limits are judged by the stop that rests, whoever's id it is kept under, and
by the shares held as it meets the gate."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import pytest
from test_simcity import RATES, ROOM, SHORT

from desk import book, book_parts2, orders, simcity, simcity_world, strategy
from desk.broker import Fill
from desk.lines import TRADED
from desk.orders import pennies
from desk.risk import AtRisk, Unrated
from desk.simcity_census import Census

HELD, MET, RISE = "L02", 21, Decimal("1.05")  #: the line held, the day a stranger comes, its rises


class _World(NamedTuple):
    """A world lived by hand: its life, and each of its buys as it met the gate."""

    life: simcity._Life
    met: simcity.Met


def _lived(root: Path) -> _World:
    """A world lived day by day: a stranger's one share lies on the held line one morning and is
    sold that day; the line then rises, and the desk trails its stop past the price paid."""
    root.mkdir()
    life = simcity._Life(root, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    line = next(x for x in life.market if x.symbol == HELD)
    with simcity._watched(life) as met:
        for n, (_, on, _) in enumerate(simcity._sessions(life)):
            if n > MET:
                bars = life.market[line]
                at = next(i for i, b in enumerate(bars) if b.day == on)
                start = bars[at - 1].close
                top = pennies(start * RISE)
                bar = replace(bars[at], open=start, high=top, low=start, close=top)
                life.market[line] = (*bars[:at], bar, *bars[at + 1 :])
                life.pretend.reopen(on, life.market)
            life.census.now(simcity.DAY)
            simcity_world.morning(life, on)
            if n == MET:
                assert HELD in book.positions(root), "the line is not held when the stranger comes"
                life.pretend.inject(HELD, 1)
            life.live(on)
    life.census.now(None)
    return _World(life, met)


def _judged(world: _World) -> tuple[list[str], list[str], list[str]]:
    """The night's own judgement of the world's buys: over the room, over the cap, not judged."""
    return simcity._past_limits(world.life, world.met, world.life.pretend.fills())


def test_a_buy_is_judged_by_the_stop_and_shares_held_after_a_stranger_came(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """World 53 on 23 Feb 2021: the desk's stop on SMGB had trailed past the price paid, kept under
    the stranger's id; the night took the first stop and called the next buy past the cap. World
    97: a third sold under a stranger's id left seven shares the desk did not hold."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)  #: no random fault
    monkeypatch.setattr(book_parts2, "TRADED", (*TRADED, *SHORT))
    five = strategy.STRATEGIES  #: under other names their stops trail, as test_simcity's do
    monkeypatch.setattr(strategy, "STRATEGIES", {f"twin_{n}": rule for n, rule in five.items()})
    stands, beside = simcity._stands, list[bool]()

    def booked(life: simcity._Life, order: orders.Order, counted: AtRisk | None) -> simcity._Stood:
        """The send path books every fill the broker has made before the gate is asked."""
        made, ledger = life.pretend.fills(), {f.execution_id for f in book.fills(life.desk)}
        missing = [f for f in made if f.execution_id not in ledger]
        assert not missing, f"{order.order_id} met the gate before these were booked: {missing}"
        today = [f for f in made if f.day == life.pretend._day and f.quantity > 0]
        beside.append(any(f.order_id != order.order_id for f in today))
        return stands(life, order, counted)

    monkeypatch.setattr(simcity, "_stands", booked)
    world = _lived(tmp_path / "sound")
    assert any(beside), "no buy met the gate after another had filled that same day"
    life = world.life
    paid = [f.price for f in life.pretend.fills() if f.quantity > 0 and f.symbol == HELD][-1]
    rests = [x for n, x in book.levels(life.desk).items() if n.endswith(f"-stranger-{HELD}-stop")]
    assert rests and rests[-1] > paid, "no stop under the stranger's id trailed past the price paid"
    bought = [f for f in life.pretend.fills() if f.quantity > 0 and f.symbol != HELD]
    assert bought, "nothing was bought after the stranger came: no buy is judged"
    assert _judged(world) == ([], [], []), "a buy inside both limits is called past one"
    with monkeypatch.context() as patch:
        patch.setattr(orders, "open_risk_limit", lambda *_: None)
        wrong = _judged(_lived(tmp_path / "forgets"))
    assert wrong[1], "a desk whose gate forgets the cap is not named once a stranger came"


def test_a_buy_is_judged_on_the_shares_held_as_it_meets_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """World 97: a third sold under a stranger's id left seven shares the desk did not hold. And a
    buy that filled and never met the gate, or met it beside a line with no count, is told."""
    life = simcity._Life(tmp_path, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    days, buy = [date(2021, 8, d) for d in (2, 3, 4, 5, 23)], "20210820-breakout_20_10-L01"
    first, stray = "20210730-breakout_20_10-L01", "20210803-stranger-L01"
    rows = (
        (first, 100, days[0]),
        (stray, 22, days[1]),
        (stray, -22, days[1]),
        (f"{stray}-tp1-d20210803", -7, days[2]),
        ("20210804-stranger-L01", 5, days[2]),  #: still held, and the gate counts it
        (f"{first}-stop", -93, days[3]),
    )
    held = [(f"X{n}", i, "L01", q, 10, on) for n, (i, q, on) in enumerate(rows)]
    book._write(tmp_path / book_parts2.LEDGER, [book_parts2.COLUMNS, *held])
    stops = ((f"{first}-stop", 9), (f"{first}-fx", 1))
    book._write(tmp_path / book_parts2.STOPS, [book_parts2.LEVELS, *stops])
    line = next(x for x in life.market if x.symbol == "L01")
    order = orders.Order(buy, line, 200, Decimal(10), Decimal(1), Decimal(9))
    monkeypatch.setattr(book, "gate", lambda *_: None)  #: its answer is never asked
    filled = [Fill("X9", buy, "L01", 200, Decimal(10), days[4])]

    def said(capital: int, cap: int, counted: AtRisk | None) -> tuple[bool, bool, bool]:
        """Whether the buy is told: over the room, over the cap in pounds, not judged."""
        life.room = replace(ROOM, capital=Decimal(capital), open_risk=Decimal(cap) / capital)
        with simcity._watched(life) as met:
            vars(book)["gate"](order, life.room, {}, None, None, None, None, counted)
        roomy, capped, unknown = simcity._past_limits(life, met, filled)
        return roomy == [buy], capped == [buy], unknown == [buy]

    small, more = {"L01": Decimal(1)}, {"L01": Decimal(50)}
    assert said(10_450, 206, None) == (False, False, False), "shares sold are counted as held"
    assert said(10_200, 206, None) == (True, False, False), "shares still held are not counted"
    assert said(10_450, 204, None)[1], "a gate handed no count hides the pounds of a held line"
    assert said(10_450, 204, small)[1], "a gate handed too small a count hides the rest"
    assert (said(10_450, 249, more)[1], said(10_450, 251, more)[1]) == (True, False), "its count"
    assert said(10_450, 900, {"L02": Unrated("USD")})[2], "a line with no rate is not told"
    book._write(tmp_path / book_parts2.STOPS, [book_parts2.LEVELS, stops[1]])
    assert said(10_450, 900, small)[2], "a held line with no stop kept is not told"
    rules = ("breakout_55_20", "balanced", "buyback", "stranger")
    lost = [f"20210820-{rule}-L01" for rule in rules]
    fills = [Fill(f"Y{i}", i, "L01", 9, Decimal(10), days[4]) for i in lost]
    unmet = simcity._past_limits(life, {}, fills)[2]
    assert unmet == lost[:1], "a filled buy that never met the gate is not named, or another is"


def test_a_buy_still_working_counts_against_the_next_once_it_fills(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two buys pass the gate before either is booked, the first on a line whose trading is
    halted: the second is judged with it, on its own line's room too, by the shares it then got."""
    life = simcity._Life(tmp_path, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    life.pretend.quiet = True  #: no random fault
    on = next(iter(life.market.values()))[30].day
    life.pretend.open(on)
    monkeypatch.setattr(book, "gate", lambda *_: None)  #: a gate that forgets what is working
    lines = {x.symbol: x for x in life.market}

    def order(rule: str, symbol: str) -> orders.Order:
        name, ten = f"{on:%Y%m%d}-{rule}-{symbol}", Decimal(10)
        return orders.Order(name, lines[symbol], 150, ten, Decimal(1), Decimal(9))

    def said(second: orders.Order, got: int) -> tuple[list[str], list[str], list[str]]:
        """What is told of both, the first of which got so many shares after the second went."""
        life.pretend.cancel()
        with simcity._watched(life) as met:
            vars(book)["gate"](first, life.room, {})
            life.pretend.place(first)
            assert life.pretend.working() == (first.order_id,), "the first buy is not at work"
            vars(book)["gate"](second, life.room, {})
        sold = ((first, got), (second, 150))
        fills = [Fill(x.order_id, x.order_id, x.line.symbol, n, x.price, on) for x, n in sold if n]
        return simcity._past_limits(life, met, fills)

    first, other = order("breakout_20_10", "L01"), order("breakout_20_10", "L02")
    same = order("breakout_55_20", "L01")
    life.pretend.halt("L01")
    life.room = replace(ROOM, capital=Decimal(10_450), open_risk=Decimal(200) / 10_450)
    assert said(other, 150) == ([], [other.order_id], []), "a buy still working is not counted"
    assert said(other, 0) == ([], [], []), "a buy that never filled is counted"
    assert said(other, 49) == ([], [], []), "more is counted than the shares it got"
    assert said(same, 150)[0] == [same.order_id], "a buy working on the line takes no room"
