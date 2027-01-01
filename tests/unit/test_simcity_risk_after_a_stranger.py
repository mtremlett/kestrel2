"""simcity: a buy's limits are judged by the stop that rests, whoever's id it is kept under."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_simcity import RATES, ROOM, SHORT

from desk import book, book_parts2, orders, simcity, simcity_world, strategy
from desk.broker import Fill
from desk.lines import TRADED
from desk.orders import pennies
from desk.simcity_census import Census

HELD, MET, RISE = "L02", 21, Decimal("1.05")  #: the line held, the day a stranger comes, its rises


def _lived(root: Path) -> simcity._Life:
    """A world lived day by day: a stranger's one share lies on the held line one morning and is
    sold that day; the line then rises, and the desk trails its stop past the price paid."""
    root.mkdir()
    life = simcity._Life(root, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    line = next(x for x in life.market if x.symbol == HELD)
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
    return life


def _judged(life: simcity._Life) -> tuple[list[str], list[str], list[str]]:
    """The night's own judgement of the world's buys: over the room, over the cap, not judged."""
    return simcity._past_limits(life, life.pretend.fills())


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
    life = _lived(tmp_path / "sound")
    paid = [f.price for f in life.pretend.fills() if f.quantity > 0 and f.symbol == HELD][-1]
    rests = [x for n, x in book.levels(life.desk).items() if n.endswith(f"-stranger-{HELD}-stop")]
    assert rests and rests[-1] > paid, "no stop under the stranger's id trailed past the price paid"
    bought = [f for f in life.pretend.fills() if f.quantity > 0 and f.symbol != HELD]
    assert bought, "nothing was bought after the stranger came: no buy is judged"
    assert _judged(life) == ([], [], []), "a buy inside both limits is called past one"
    with monkeypatch.context() as patch:
        patch.setattr(orders, "open_risk_limit", lambda *_: None)
        wrong = _judged(_lived(tmp_path / "forgets"))
    assert wrong[1], "a desk whose gate forgets the cap is not named once a stranger came"

    days, buy = [date(2021, 8, d) for d in (2, 3, 4, 5, 23)], "20210820-breakout_20_10-L01"
    first, stray = "20210730-breakout_20_10-L01", "20210803-stranger-L01"
    rows = (
        (first, 100, days[0]),
        (stray, 22, days[1]),
        (stray, -22, days[1]),
        (f"{stray}-tp1-d20210803", -7, days[2]),
        ("20210804-stranger-L01", 5, days[2]),  #: still held: the desk's own sale takes none
        (f"{first}-stop", -93, days[3]),
        (buy, 200, days[4]),
    )
    fills = tuple(Fill(f"X{n}", i, "L01", q, Decimal(10), on) for n, (i, q, on) in enumerate(rows))
    size = {i: [i, str(q), "10", "1", "9"] for i, q in ((first, 100), (buy, 200))}
    stops = {f"{i}-{what}": Decimal(n) for i in size for what, n in (("stop", 9), ("fx", 1))}
    monkeypatch.setattr(book, "fills", lambda _: fills)
    monkeypatch.setattr(book_parts2, "_sizes", lambda _: size)
    monkeypatch.setattr(book_parts2, "levels", lambda _: stops)
    life.room = replace(ROOM, capital=Decimal(10_200))  #: a line's room holds 200 shares, not 207
    assert simcity._past_limits(life, fills)[0] == [], "shares sold are still counted as held"
    lost = [f"20210820-{rule}-L01" for rule in ("breakout_55_20", "balanced", "buyback")]
    unbooked = (*fills, *(Fill(f"Y{i}", i, "L01", 9, Decimal(10), days[4]) for i in lost))
    said = simcity._past_limits(life, unbooked)[2]
    assert said == lost[:1], "a filled buy the ledger lacks is not named, or one never judged is"
