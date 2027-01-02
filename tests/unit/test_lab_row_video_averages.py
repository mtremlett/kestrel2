"""RB-1164: three of his ten video rules, the averages: Zero-Lag, Hull and the Alligator."""

from __future__ import annotations

import math
import random
import tomllib
from datetime import date
from decimal import Decimal

from desk import venues
from desk.store import Bar
from lab import card_rows
from lab.block_own_video_averages import VIDEO_AVERAGE_BLOCKS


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


def _smoothed(values: list[float], n: int, weight: float) -> list[float]:
    """An average begun as the plain mean of its first n, each new value given `weight`."""
    out, value = [math.nan] * len(values), math.nan
    for at in range(n - 1, len(values)):
        value = sum(values[:n]) / n if at == n - 1 else value + weight * (values[at] - value)
        out[at] = value
    return out


def _weighted(values: list[float], n: int, at: int) -> float:
    """The linearly weighted average of the n values up to `at`, the newest the heaviest."""
    window = values[at - n + 1 : at + 1]
    return sum(w * v for w, v in enumerate(window, 1)) / (n * (n + 1) / 2)


def _over(a: list[float], b: list[float]) -> list[bool | None]:
    """Whether a stands over b, None while either is not known."""
    return [None if math.isnan(x + y) else x > y for x, y in zip(a, b, strict=True)]


def _states(bars: list[Bar]) -> dict[str, list[bool | None]]:
    close = [float(bar.close) for bar in bars]
    middle = [(float(bar.high) + float(bar.low)) / 2 for bar in bars]
    none = [math.nan]
    e = _smoothed(close, 15, 2 / 16)
    less = [2 * c - v for c, v in zip(close[14:], e[14:], strict=True)]
    z = none * 14 + _smoothed(less, 15, 2 / 16)
    raw = [2 * _weighted(close, 27, n) - _weighted(close, 55, n) for n in range(54, len(close))]
    h = none * 60 + [_weighted(raw, 7, n) for n in range(6, len(raw))]
    lips = none * 3 + _smoothed(middle, 5, 1 / 5)[:-3]
    jaw = none * 8 + _smoothed(middle, 13, 1 / 13)[:-8]
    return {"zero_lag": _over(z, e), "hull": _over(h, none * 2 + h[:-2]), "jaw": _over(lips, jaw)}


def _fires(name: str, bars: list[Bar], **settings: object) -> list[int]:
    """The days on which a part fires, the first being 0."""
    part = VIDEO_AVERAGE_BLOCKS[name].make(**settings)
    return [n for n, bar in enumerate(bars) if part.see(bar, False)]


def _turns(up: list[bool | None], to: bool) -> list[int]:
    """The days the state becomes `to` from its opposite; an unknown day starts no turn."""
    return [n for n in range(1, len(up)) if up[n] is to and up[n - 1] is (not to)]


def _framed(name: str, entry: str, exit_: str, **settings: int) -> None:
    """The row is on SPY, long or cash, in the frame of the two video rules already on main."""
    assert name in {path.stem for path in card_rows.CARDS.glob("*.toml")}, f"no row {name}"
    row = card_rows.one(name)
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "next_open")
    raw = tomllib.loads((card_rows.CARDS / f"{name}.toml").read_text(encoding="utf-8"))
    assert (raw["entry"], raw["exit"], raw["prices"]) == (entry, exit_, "as_traded")
    assert (raw["filter"], raw["stop"]) == ("close_over_ema", "atr_ratchet")
    assert raw["params"]["entry"] == raw["params"]["exit"] == settings
    assert raw["params"]["filter"] == {"n": 200}
    assert raw["params"]["stop"] == {"n": 14, "k": "1.5", "step": 0}


def test_zero_lag_hull_and_alligator_turn_on_the_days_their_page_works_out() -> None:
    _framed("video_zero_lag_15", "zero_lag_turns_up", "zero_lag_turns_down", n=15)
    _framed("video_hull_55", "hull_two_back_turns_up", "hull_two_back_turns_down", n=55)
    _framed("video_alligator", "alligator_opens_up", "alligator_opens_down", jaw=13, lips=5)
    for seed in range(4):
        bars = _bars(seed, 500)
        state = _states(bars)
        for to, way in ((True, "up"), (False, "down")):
            asked = {
                "zero_lag": _fires(f"zero_lag_turns_{way}", bars, n=15),
                "hull": _fires(f"hull_two_back_turns_{way}", bars, n=55),
                "jaw": _fires(f"alligator_opens_{way}", bars, jaw=13, lips=5),
            }
            for name, days in asked.items():
                want = _turns(state[name], to)
                assert len(want) >= 3 and days == want, f"{name} {way}, market {seed}"
