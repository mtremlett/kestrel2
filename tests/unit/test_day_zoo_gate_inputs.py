"""day_zoo: the zoo's buys and an incubating strategy's give the buy gate every input it asks."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, ClassVar

import pytest
from test_bar_rounds import _Flip
from test_running import MON, _desk

from desk import (
    bar_rounds,
    book,
    day,
    day_money,
    day_parts,
    day_zoo,
    incubation,
    intraday,
    kill,
    orders,
    strategy,
    venues,
)
from desk.broker import Pretend
from desk.lines import TRADED, YARDSTICK
from desk.orders import ZOO_DAY, Order, Settings
from desk.store import Bar
from desk.strategy import CLOSES, Declared, Timeframe

TODAY = MON.date()
TWIN = next(
    line
    for line in TRADED
    if (line.venue, line.currency, line.leverage) == ("LSE", "GBP", 1) and line != YARDSTICK
)
EVE = venues.sessions("LSE", TODAY - timedelta(days=7), TODAY - timedelta(days=1))[-1]
BARS = {
    line: tuple(Bar(d, *(Decimal(40),) * 4, 10**7) for d in (EVE, TODAY))
    for line in (YARDSTICK, TWIN)
}
MARKET = YARDSTICK.underlying or YARDSTICK.symbol
SWINGS, OTHERS = (0.01, -0.01) * 10, (0.01, 0.01, -0.01, -0.01) * 5
DAILY_AGE = day_parts.closed_age(YARDSTICK, EVE, TODAY)


class _In:
    """Always in the market."""

    declared: ClassVar[Declared] = Declared(Timeframe.DAILY, None, (YARDSTICK,), CLOSES)

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return True


def _daily(root: Path, broker: Pretend, room: Settings, **rule: Any) -> None:
    """The day's own round, with the zoo on or an incubating strategy handed to it."""
    before = {YARDSTICK: BARS[YARDSTICK][:1]}
    day.trade(root, before, broker, room, TODAY, {"GBP": Decimal(1)}, **rule)


def _zoo_day(root: Path, broker: Pretend, room: Settings) -> None:
    _daily(root, broker, room, zoo=True)


def _incubating(root: Path, broker: Pretend, room: Settings) -> None:
    _daily(
        root,
        broker,
        room,
        incubating=[incubation.Incubated("r", _In, frozenset({YARDSTICK.symbol}))],
    )


def _five_minutes(root: Path, broker: Pretend, room: Settings) -> None:
    """The five-minute round, a minute after its bar ended."""
    open_ = venues.hours("LSE", TODAY).open
    kill.drill(root, open_)
    desk = replace(_desk(root)[0], zoo=True, room=room)
    now = open_ + timedelta(minutes=6)
    bar_rounds._intraday(desk, broker, "LSE", now, [])  # type: ignore[arg-type]


ROUNDS: dict[str, tuple[Callable[[Path, Pretend, Settings], None], str, Settings, object]] = {
    "zoo": (_zoo_day, "zoo_in", ZOO_DAY, DAILY_AGE),
    "incubating": (_incubating, "inc_r", incubation.SMALL, DAILY_AGE),
    "five": (_five_minutes, "zoo_flip", ZOO_DAY, None),
}


def _lived(
    root: Path, patch: pytest.MonkeyPatch, name: str, pounds: Decimal, twin: tuple[float, ...]
) -> tuple[int, dict[str, Any]]:
    """One of the three rounds, lived beside a held line of its own side: the shares it bought, and
    all its buy told the gate. pounds: what the desk's reader says the market controls already."""
    live, rule, pot, _ = ROUNDS[name]
    root.mkdir()
    broker, asked, gate = Pretend(BARS, {}), dict[str, Any](), orders.gate
    broker.open(TODAY)
    held = Order(
        f"{EVE:%Y%m%d}-{rule}-{TWIN.symbol}", TWIN, 1, Decimal(40), Decimal(1), Decimal(36)
    )
    assert book.send(root, broker, held, pot).filled == 1

    def listening(*args: Any) -> str | None:
        told = inspect.signature(gate).bind(*args).arguments
        if told["order"].line == YARDSTICK:
            asked.update(told)
        return gate(*args)

    patch.setattr(book, "gate", listening)
    patch.setattr(day_money, "exposure", lambda *_: {MARKET: pounds})
    patch.setattr(day_parts, "moves", lambda *_: {YARDSTICK.symbol: SWINGS, TWIN.symbol: twin})
    live(root, broker, Settings(Decimal(10_000)))
    patch.setattr(book, "gate", gate)
    return book.positions(root).get(YARDSTICK.symbol, 0), asked


@pytest.fixture(autouse=True)
def _rules(monkeypatch: pytest.MonkeyPatch) -> None:
    """One daily and one five-minute zoo rule, on one line; the desk's own rules decide nothing."""
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_flip": _Flip})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (YARDSTICK,))
    monkeypatch.setattr(day_zoo, "POLLED_LINES", (YARDSTICK, TWIN))
    monkeypatch.setattr(bar_rounds, "QUOTED", {YARDSTICK.symbol: Decimal("0.0005")})


def test_day_zoo_and_incubation_buys_give_the_gate_every_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    share = Settings(Decimal(10_000)).underlying * 10_000  #: of the desk's capital, no small pot's
    for name, (*_, age) in ROUNDS.items():
        past, _ = _lived(tmp_path / f"{name}-past", monkeypatch, name, share - 1, OTHERS)
        assert past == 0, f"{name}: bought past the one-market cap, which was never asked"
        beside, _ = _lived(tmp_path / f"{name}-twin", monkeypatch, name, share - 500, SWINGS)
        assert beside == 0, f"{name}: bought beside a held line that moves as it does"
        bought, told = _lived(tmp_path / name, monkeypatch, name, share - 500, OTHERS)
        assert bought > 0, f"{name}: a buy within every limit was refused"
        assert told["exposure"] == {MARKET: share - 500}, name
        assert told["moves"] == {YARDSTICK.symbol: SWINGS, TWIN.symbol: OTHERS}, name
        if age is not None:
            assert (told["price_age"], told["bar"]) == age, name
        else:
            assert told["bar"] == timedelta(minutes=5), name
            assert timedelta(0) < told["price_age"] <= timedelta(minutes=5), name
