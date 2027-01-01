"""After a big fall an incubating strategy's buy waits for his restart rule (Part of RB-1255)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import ClassVar

import pytest
from test_tickets import DAYS, RATES, ROOM, Home
from test_tickets_restart import WON, _fallen

from desk import book, day, day_parts, incubation, strategy
from desk.broker import Pretend
from desk.lines import YARDSTICK
from desk.store import Bar
from desk.strategy import CLOSES, Declared, Timeframe


class _In:
    """Always in the market."""

    declared: ClassVar[Declared] = Declared(Timeframe.DAILY, None, (YARDSTICK,), CLOSES)

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return True


class _Out(_In):
    """Never in the market: what it holds, it sells."""

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return False


def _down(folder: Path, lost: int) -> Home:
    """A desk that lost so much on 31 October, its broker knowing the fund's prices too."""
    home = _fallen(folder, lost)
    home.broker = Pretend(home.prices, {})
    home.broker.open(DAYS[1])
    return home


def _morning(home: Home, on: date, maker: type[strategy.Rule]) -> book.Sent:
    """The one answer of a day's trading with one incubating rule handed and no ticket."""
    saved = {line: [b for b in bars if b.day < on] for line, bars in home.prices.items()}
    rule = incubation.Incubated("r", maker, frozenset({YARDSTICK.symbol}))
    (said,) = day.trade(home.root, saved, home.broker, ROOM, on, RATES, incubating=(rule,))
    return said


def test_an_incubating_buy_waits_for_the_restart_rule_after_a_big_fall_and_its_sale_never_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    small = _morning(_down(tmp_path / "small", 30_000), DAYS[1], _In)  #: 35,100 is the limit
    assert small.filled > 0, small.reason
    released = _down(tmp_path / "released", 40_000)
    release = released.root / day_parts.FALL_RELEASE
    release.write_text(WON.isoformat(), encoding="utf-8")
    bought = _morning(released, DAYS[1], _In)
    assert bought.filled == small.filled, bought.reason
    release.unlink()  #: the fall is back in force: what is held is still sold
    released.broker.open(DAYS[2])
    sold = _morning(released, DAYS[2], _Out)
    assert sold.filled == bought.filled and book.positions(released.root) == {}, sold.reason
    bare = _morning(_down(tmp_path / "bare", 40_000), DAYS[1], _In)
    assert bare.filled == 0 and "restart refused" in str(bare.reason), bare
    unread = _down(tmp_path / "unread", 40_000)
    (unread.root / day_parts.FALL_CAUSE).write_text("a bad week\n", encoding="utf-8")
    said = _morning(unread, DAYS[1], _In)
    assert said.filled == 0 and "fall_cause.txt must hold" in str(said.reason), said
