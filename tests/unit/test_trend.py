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


def test_the_us_index_line_is_read_from_the_references() -> None:
    """SPY is named by INDEX and held in REFERENCE, so it may leave LINES and still be read."""
    spy = next(line for line in REFERENCE if line.symbol == trend.INDEX["US"])
    us = Line("XYZ", "US", "USD", 1)
    seen = {spy.symbol: _bars(DOWN)}
    assert spy.venue == "US" and spy.retail is False
    assert trend.INDEX["LSE"] in {line.symbol for line in LINES}
    assert "SPY, the US index line" in str(trend.refusal("o-1", us, _bars(UP), seen))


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


def test_a_buy_by_the_five_under_a_falling_index_is_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """His 18 Dec: the index filter is the desk's own addition, as is a line's own 200-day gate
    on a rule that names none. A band buy and a 50/200 cross, each closing under its own 200-day
    average, are both sent while the index falls; a zoo rule keeps the gate, refused as before."""
    days = venues.sessions("LSE", date(2024, 1, 2), date(2025, 6, 30))
    index = Line("ISF", "LSE", "GBP", 1)
    settings = Settings(Decimal(10_000), new_lines=5, correlation=Decimal(2))
    planted = {
        "bollinger_pullback": [20] * 200 + [10] * 20 + [9, 10.5, 10.5],
        "trend_50_200": [10] * 170 + [8] * 40 + [14] * 16 + [9.5, 9.5, 9.5],
    }
    for rule, series in planted.items():
        line = Line("A", "LSE", "GBP", 1)
        archive = {line: _bars(series, days), index: _bars(DOWN + [DOWN[-1]] * 60, days)}
        on = days[len(series) - 2]
        past = {k: tuple(b for b in v if b.day < on) for k, v in archive.items()}
        broker = Pretend(archive, {})
        broker.open(on)
        sent_ = day.trade(tmp_path / rule, past, broker, settings, on, {"GBP": Decimal(1)})
        (own,) = [s for s in sent_ if f"-{rule}-" in s.order_id]
        assert own.blocker is None, own.reason
    held = intraday.zoo_lines()[0]
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo-t": _AlwaysIn})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (held,))
    zoo_days = days[:210]
    archive = {held: _bars(UP + [999] * 10, zoo_days), index: _bars(DOWN + [1] * 10, zoo_days)}
    sent: list[book.Sent] = []
    (tmp_path / "zoo").mkdir()
    day_zoo._zoo(
        tmp_path / "zoo", Pretend(archive, {}), zoo_days[-1], None, {held.symbol: held}, archive,
        {"GBP": Decimal(1)}, sent,
    )  # fmt: skip
    assert any("ISF, the LSE index line, closed under" in str(s.reason) for s in sent)


def test_the_day_tells_each_venues_index_over_or_under_its_200_day_average_before_its_orders(
    tmp_path: Path,
) -> None:
    """Tenet 179: the paper day reads the market's weather as its buy filter reads it, and tells
    it once, before any order: the London index over or under its 200-day average, and a venue's
    index the day was not handed is said not judged, never guessed."""
    days = venues.sessions("LSE", date(2024, 1, 2), date(2025, 6, 30))[:212]
    line, index = Line("A", "LSE", "GBP", 1), Line("ISF", "LSE", "GBP", 1)
    for n, (closes, said) in enumerate(((UP, "ISF over"), (DOWN, "ISF under"))):
        archive = {line: _bars([10] * 212, days), index: _bars(closes + [closes[-1]] * 12, days)}
        on = days[-1]
        past = {k: tuple(b for b in v if b.day < on) for k, v in archive.items()}
        broker = Pretend(archive, {})
        broker.open(on)
        told: list[tuple[str, str]] = []
        day.trade(
            tmp_path / str(n), past, broker, Settings(Decimal(10_000)), on,
            {"GBP": Decimal(1)}, lambda name, words, t=told: t.append((name, words)),
        )  # fmt: skip
        weather = [words for name, words in told if name == f"weather {on}"]
        assert len(weather) == 1, f"the day's weather told {len(weather)} times: {told}"
        assert f"{said} its 200-day average" in weather[0], weather[0]
        assert "SPY" in weather[0] and "not judged" in weather[0], weather[0]
