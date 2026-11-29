"""trend: no new buy in a line under its own 200-day average, nor while its venue's index line
is under its own; each refusal says why. Above both, the buy stands (R-RUNNER-544)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import day, trend, venues
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar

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


def test_the_day_refuses_a_filtered_buy_on_the_morning_list_and_sends_an_unfiltered_one(
    tmp_path: Path,
) -> None:
    """Through day.trade: the signal buys 9 after a flat 10 (Bollinger); 200 sessions before it
    at 20 put the line under its average, at 5 over it; the index falling is under its own."""
    days = venues.sessions("LSE", date(2024, 1, 2), date(2025, 6, 30))
    closes = [10] * 20 + [9, 10.5, 10.5]
    for n, (before, index, blocker) in enumerate(
        ((20, UP, Blocker.GATE), (5, DOWN, Blocker.GATE), (5, UP, None))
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
