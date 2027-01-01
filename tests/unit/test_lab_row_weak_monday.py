"""RB-1153: SPY held over its 200-day average; under it, weak Mondays held to the week's end."""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal

from desk import venues
from desk.store import Bar
from lab import card_rows
from lab.block_own_weak_monday import WEAK_MONDAY_BLOCKS

NAME = "sp500_trend200_monday"
MONDAY = 0


def _bars(seed: int, count: int, drift: float = 0.0004) -> list[Bar]:
    """Made-up sessions: a random walk with its opens, highs and lows, the same every time."""
    rng = random.Random(seed)  # noqa: S311 - made-up prices, not a secret
    days = venues.sessions("US", date(2015, 1, 2), date(2024, 12, 31))[:count]
    close, out = 100.0, []
    for day in days:
        opened = close * (1 + rng.gauss(0, 0.004))
        close = opened * (1 + rng.gauss(drift, 0.013))
        high = max(opened, close) * (1 + abs(rng.gauss(0, 0.005)))
        low = min(opened, close) * (1 - abs(rng.gauss(0, 0.005)))
        o, h, lo, c = (Decimal(f"{price:.2f}") for price in (opened, high, low, close))
        out.append(Bar(day, o, h, lo, c, rng.randrange(1000, 9000)))
    return out


def _held(name: str, bars: list[Bar]) -> list[int]:
    """The days after whose close the row is in, the first being 0."""
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants) if want]


def _ends_week(day: date) -> bool:
    """Whether New York holds no later session in the day's week."""
    left = [day + timedelta(n) for n in range(1, 5 - day.weekday())]
    return not any(venues.sessions("US", one, one) for one in left)


def _reckoned(bars: list[Bar]) -> tuple[list[int], int]:
    """The page's rule worked out on its own; the days held, and the Monday holdings sold."""
    closes = [bar.close for bar in bars]
    held, inside, trend, weak = list[int](), False, False, 0
    for n, bar in enumerate(bars):
        if n < 199:
            continue
        average, was = sum(closes[n - 199 : n + 1]) / 200, bars[n - 1]
        over, under = bar.close > average, bar.close < average
        monday = bar.day.weekday() == MONDAY and bar.day - was.day == timedelta(3)
        if inside:
            trend = trend or over
            out = under and (trend or _ends_week(bar.day))
            weak += out and not trend
            inside = not out
        elif over or (under and monday and bar.close < was.low):
            inside, trend = True, over
        held += [n] if inside else []
    return held, weak


def test_spy_is_held_over_its_average_and_on_weak_mondays_to_friday_under_it() -> None:
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    row = card_rows.one(NAME)
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "same_close")
    assert row.rule is not None and {row.rule.entry, row.rule.exit} == set(WEAK_MONDAY_BLOCKS)
    weeks = 0
    for seed in range(6):
        bars = _bars(seed, 1200, drift=0.0)
        want, weak = _reckoned(bars)
        assert _held(NAME, bars) == want, f"market {seed}"
        weeks += weak
    assert weeks >= 5, "the markets try Monday holdings sold at the week's end"
