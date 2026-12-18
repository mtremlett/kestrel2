"""trend: no new buy in a line under its own 200-day average, nor while its venue's index line
is under its own; each refusal says why. Above both, the buy stands (R-RUNNER-544)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import ClassVar

import pytest

from desk import book, day, day_zoo, intraday, trend, venues
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import LINES, REFERENCE, Line
from desk.orders import Settings
from desk.store import Bar
from desk.strategy import CLOSES, Declared, Timeframe

UP = [100 + i for i in range(200)]
DOWN = UP[::-1]


def _bars(closes: Sequence[float], days: Sequence[date] = ()) -> tuple[Bar, ...]:
    days = days or [date(2024, 1, 1) + timedelta(i) for i in range(len(closes))]
    return tuple(
        Bar(d, (c := Decimal(str(x))), c, c, c, 10**7) for d, x in zip(days, closes, strict=False)
    )


def test_a_line_or_an_index_under_its_200_day_average_refuses_the_buy_and_says_why() -> None:
    line = Line("XYZ", "LSE", "GBP", 1)
    for own, index, why in (
        (DOWN, UP, "XYZ closed under its 200-day average"),
        (UP, DOWN, "ISF, the LSE index line, closed under its 200-day average"),
        (UP, UP, None),
        (DOWN[:50], DOWN[:50], None),  #: too young to judge: the buy stands
    ):
        no = trend.refusal("o-1", line, _bars(own), {"ISF": _bars(index)})
        assert (no and no[1], no and str(why) in no[0]) == (
            (Blocker.GATE, True) if why else (None, None)
        )


def test_a_buy_by_the_five_under_a_falling_index_is_sent() -> None:
    """The five are not held to the index; only rsi2 and the %b pullback to their own line's
    average; a zoo buy keeps both gates."""
    line = Line("XYZ", "US", "USD", 1)
    for strategy, own, index in (
        ("trend_50_200", UP, DOWN),  #: sent under a falling SPY
        ("trend_50_200", DOWN, UP),  #: its own line's average is not its rule
        ("rsi2_pullback", UP, DOWN),
        ("rsi2_pullback", DOWN, UP),  #: refused
        ("bollinger_pullback", DOWN, UP),  #: refused
        ("zoo_x", UP, DOWN),  #: refused
    ):
        no = trend.refusal(f"20241231-{strategy}-XYZ", line, _bars(own), {"SPY": _bars(index)})
        assert (no is not None) == (
            (strategy, own, index)
            in (
                ("rsi2_pullback", DOWN, UP),
                ("bollinger_pullback", DOWN, UP),
                ("zoo_x", UP, DOWN),
            )
        )


def test_the_us_index_line_is_read_from_the_references() -> None:
    """SPY is named by INDEX and held in REFERENCE, so it may leave LINES and still be read."""
    spy = next(line for line in REFERENCE if line.symbol == trend.INDEX["US"])
    us = Line("XYZ", "US", "USD", 1)
    seen = {spy.symbol: _bars(DOWN)}
    assert spy.venue == "US" and spy.retail is False
    assert trend.INDEX["LSE"] in {line.symbol for line in LINES}
    assert "SPY, the US index line" in str(trend.refusal("o-1", us, _bars(UP), seen))


def test_the_day_refuses_a_filtered_buy_on_the_morning_list_and_sends_an_unfiltered_one(
    tmp_path: Path,
) -> None:
    """Through day.trade: the signal buys 9 after a flat 10 (Bollinger); 200 sessions before it
    at 20 put the line under its average, at 5 over it; the index falling is under its own."""
    days = venues.sessions("LSE", date(2024, 1, 2), date(2025, 6, 30))
    closes = [10] * 20 + [9, 10.5, 10.5]
    for n, (before, index, blocker) in enumerate(
        ((20, UP, Blocker.GATE), (5, DOWN, None), (5, UP, None))  #: the five ignore the index
    ):
        line = Line("A", "LSE", "GBP", 1)
        series = [before] * 200 + closes
        archive = {
            line: _bars(series, days),
            Line("ISF", "LSE", "GBP", 1): _bars(index + [index[-1]] * 30, days),
        }
        on = days[len(series) - 2]
        past = {k: tuple(b for b in v if b.day < on) for k, v in archive.items()}
        broker = Pretend(archive, {})
        broker.open(on)
        settings = Settings(Decimal(10_000), new_lines=5, correlation=Decimal(2))
        first = day.trade(tmp_path / str(n), past, broker, settings, on, {"GBP": Decimal(1)})[0]
        assert (first.order_id.endswith("A"), first.blocker) == (True, blocker)


class _AlwaysIn:
    """A zoo rule that always wants to be in."""

    declared: ClassVar[Declared] = Declared(Timeframe.DAILY, None, LINES, CLOSES)

    def step(self, bar: Bar, holding: bool) -> bool:
        return bar.volume >= 0 or holding  #: every bar has a volume: always in


def test_the_zoo_refuses_a_filtered_buy_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A zoo rule that always wants in: under its 200-day average it is refused with the cause,
    over it (and the index over its own) it buys."""
    days = venues.sessions("LSE", date(2024, 1, 2), date(2025, 6, 30))[:210]
    line = intraday.zoo_lines()[0]
    index = Line("ISF", "LSE", "GBP", 1)
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo-t": _AlwaysIn})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (line,))
    for n, own in enumerate((DOWN + [1] * 10, UP + [999] * 10)):
        archive = {line: _bars(own, days), index: _bars(UP + [999] * 10, days)}
        sent: list[book.Sent] = []
        (tmp_path / str(n)).mkdir()
        broker = Pretend(archive, {})
        day_zoo._zoo(
            tmp_path / str(n), broker, days[-1], None, {line.symbol: line}, archive,
            {"GBP": Decimal(1)}, sent,
        )  # fmt: skip
        assert (n == 0) == any("200-day" in str(s.reason) for s in sent)
