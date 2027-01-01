"""The order test's buys: each tells the gate its price's age, and an old one is waited on."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_conformance import LAST, MON, _fetch, _world

from desk import bars, clearance, conformance, keeper
from desk import conformance_tape as tape
from desk.broker import Pretend, Report
from desk.lines import Line
from desk.orders import Order, Sale
from desk.spans import Five

BAR = timedelta(minutes=5)
TWO_BARS = 2 * BAR  #: the gate's own limit on the age of a buy's price
OLD, SHORT = MON - timedelta(minutes=40), timedelta(minutes=30)


class _Desk:
    """A clock that only waiting moves, the prices the desk's watch has stored by each moment (a
    share of each line's close, so the price itself says which bar it is), and each buy sent."""

    def __init__(self, patch: pytest.MonkeyPatch) -> None:
        self.now, self.stored = MON, [(OLD, OLD, Decimal("1.02"))]  #: kept at, bar's start, price
        self.buys: list[tuple[Order, datetime]] = []  #: at the account's broker
        self.beside: list[Order] = []  #: at the pretend one run beside it
        self.slow = timedelta(0)  #: how long the broker takes over each sale
        self.broker = _world(patch)
        patch.setattr(bars, "five", self._five)
        place = Pretend.place

        def seen(broker: Pretend, order: Order | Sale) -> Report:
            if broker is self.broker:
                if isinstance(order, Order):
                    self.buys.append((order, self.now))
                else:
                    self.now += self.slow
            elif isinstance(order, Order) and "conf" in order.order_id:
                self.beside.append(order)
            return place(broker, order)

        patch.setattr(Pretend, "place", seen)

    def _five(self, _path: Path, line: Line, *_: object) -> tuple[Five, ...]:
        close = Decimal(LAST.get(line.symbol, (50, 1))[0])
        kept = [(start, part) for at, start, part in self.stored if at <= self.now]
        return tuple(Five(start, *(close * part,) * 4, 1) for start, part in kept)

    def wait(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)

    def run(self, home: Path, seeded: bool) -> tuple[bool, str]:
        root = home / "conformance"
        return conformance.trade(root, "london", lambda: self.now, self.wait, seeded)

    def judged(self) -> None:
        """Every buy told its price's age, the true one, no older than the gate allows."""
        assert self.buys and self.beside, "no buy was sent at all"
        for order in (*self.beside, *(order for order, _ in self.buys)):
            assert order.aged is not None, f"{order.order_id} never said how old its price is"
            assert order.aged[1] == BAR and order.aged[0] <= TWO_BARS, order.order_id
        for order, at in self.buys:
            close = Decimal(LAST[order.line.symbol][0])
            start = next(s for _, s, part in self.stored if close * part == order.market)
            assert order.aged == (at - start - BAR, BAR), order.order_id


def _three_mornings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, seeded: bool) -> None:
    # 1. The newest price is 35 minutes old; the next is stored three minutes on: waited for.
    with monkeypatch.context() as patch:
        desk = _Desk(patch)
        desk.stored.append((MON + timedelta(minutes=3), MON - BAR, Decimal("1.03")))
        good, said = desk.run(tmp_path / "waited", seeded)
        desk.judged()
        assert good, said
        assert MON + timedelta(minutes=3) <= desk.now < MON + SHORT

    # 2. None comes: nothing is sent, it is told as a run not made, and the day still owes one,
    #    which the next round makes as soon as a price is there. Another line lacks Friday's bar:
    #    that fault never hides the old price.
    with monkeypatch.context() as patch:
        desk, home = _Desk(patch), tmp_path / "never"
        patch.setattr(
            keeper,
            "saved",
            lambda _home, day, lines: (
                {x: _fetch(x, day) if x.symbol == "ISF" else () for x in lines},
                set(),
            ),
        )
        desk.stored.append((MON, MON + timedelta(hours=1), Decimal("1.09")))  #: a bar still forming
        good, said = desk.run(home, seeded)
        assert not good and not desk.buys, said
        assert said.endswith(tape.NOT_MADE) and " old" in said, said
        assert MON < desk.now < MON + SHORT, "it waits, and never past its own time"
        assert tape.made(home / "conformance", "london", desk.now) == ("", False)
        desk.stored.append((desk.now, desk.now - BAR, Decimal("1.03")))
        good, said = desk.run(home, seeded)
        desk.judged()
        assert good, said

    # 3. The price grows old while the run goes on (each sale takes eight minutes): a later buy
    #    reads the store again, and is never sent on the price the run began with.
    with monkeypatch.context() as patch:
        desk = _Desk(patch)
        desk.slow = timedelta(minutes=8)
        for n in range(12):
            part = Decimal("1.03") + n * Decimal("0.0001")
            desk.stored.append((MON + n * BAR, MON + (n - 1) * BAR, part))
        good, said = desk.run(tmp_path / "slow", seeded)
        desk.judged()
        assert good, said
        assert len({order.market for order, _ in desk.buys}) > 1

    # 4. No newer price comes for a later buy: waited on, the gate refuses it, the run fails, named.
    with monkeypatch.context() as patch:
        desk = _Desk(patch)
        desk.slow = timedelta(minutes=12)
        desk.stored.append((MON, MON - BAR, Decimal("1.03")))
        good, said = desk.run(tmp_path / "later", seeded)
        desk.judged()
        assert not good and " FAILED: " in said and "min old, over 2 bars" in said, said

    # 5. The price grows old while the check before a buy is asked: waited on again, then sent.
    with monkeypatch.context() as patch:
        desk, check, slow = _Desk(patch), clearance.check, [timedelta(minutes=11)]

        def slowly(*asked: Any) -> clearance.Check:
            if desk.beside and slow:  #: the first check once the run is planned
                desk.now += slow.pop()
            return check(*asked)

        patch.setattr(clearance, "check", slowly)
        desk.stored.append((MON, MON - BAR, Decimal("1.03")))
        desk.stored.append((MON + timedelta(minutes=12), MON + BAR, Decimal("1.04")))
        good, said = desk.run(tmp_path / "checked", seeded)
        desk.judged()
        assert good and not slow, said

    # 6. The wait ends where a desk round is near: nothing is sent, and it is never excused.
    with monkeypatch.context() as patch:
        desk = _Desk(patch)
        desk.now, near = MON.replace(hour=14, minute=16), MON.replace(hour=14, minute=20)
        desk.stored.append((near, near - BAR, Decimal("1.03")))
        good, said = desk.run(tmp_path / "round", seeded)
        assert not good and not desk.buys, said
        assert "a desk round" in said and " old" in said and said.endswith(tape.NOT_MADE), said


def test_conformance_every_buy_tells_its_prices_age_and_an_old_price_is_waited_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for seeded in (False, True):  #: the day's order test, and the soak's
        _three_mornings(monkeypatch, tmp_path / f"seeded-{seeded}", seeded)
