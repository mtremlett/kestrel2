"""RB-1153: SPY sold a fifth off its high, bought back after 18 closes over its 200-day average."""

from __future__ import annotations

import random
from datetime import date
from decimal import Decimal

from desk import venues
from desk.store import Bar
from lab import card_rows
from lab.block_own_deep_fall import DEEP_FALL_BLOCKS

NAME = "sp500_drawdown20_recover200"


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


def _reckoned(bars: list[Bar]) -> list[int]:
    """The page's rule worked out on its own, apart from the row's parts."""
    closes = [bar.close for bar in bars]
    held, inside, peak, run = list[int](), False, Decimal(0), 0
    for n, close in enumerate(closes):
        average = sum(closes[n - 199 : n + 1]) / 200 if n >= 199 else None
        run = run + 1 if average is not None and close > average else 0
        if inside:
            peak = max(peak, close)
            inside = close > peak * Decimal("0.8")
        elif n == 0 or run >= 18:
            inside, peak = True, close
        held += [n] if inside else []
    return held


def test_spy_is_sold_a_fifth_off_its_high_and_bought_back_after_eighteen_closes_over_its_average() -> (  # noqa: E501
    None
):
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    row = card_rows.one(NAME)
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "same_close")
    assert row.rule and {row.rule.entry, row.rule.exit} == set(DEEP_FALL_BLOCKS), "its own two"
    days = venues.sessions("US", date(2015, 1, 2), date(2016, 12, 30))[:241]
    closes = map(Decimal, [100] + [80] * 240)
    level = [Bar(d, c, c, c, c, 1) for d, c in zip(days, closes, strict=True)]
    assert _held(NAME, level) == [0], "a close level with its average is not over it"
    sold = bought = 0
    for seed in range(5):
        bars = _bars(seed, 1500, drift=0.0)
        want = _reckoned(bars)
        assert _held(NAME, bars) == want, f"market {seed}"
        inside = set(want)
        assert 0 in inside, "held from the first close"
        sold += sum(n - 1 in inside and n not in inside for n in range(1, len(bars)))
        bought += sum(n - 1 not in inside and n in inside for n in range(1, len(bars)))
    assert sold >= 2 and bought >= 1, "the markets try both a sale and a buying back"
