"""RB-1164: two of his ten video rules, the Ultimate RSI and the Nadaraya-Watson kernel."""

from __future__ import annotations

import math
import random
import tomllib
from datetime import date
from decimal import Decimal

from desk import venues
from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_video_kernel import VIDEO_KERNEL_BLOCKS


def _bars(seed: int) -> list[Bar]:
    """500 made-up sessions: a random walk with opens, highs and lows, the same every time."""
    rng = random.Random(seed)  # noqa: S311 - made-up prices, not a secret
    close, out = 100.0, []
    for day in venues.sessions("US", date(2015, 1, 2), date(2016, 12, 31))[:500]:
        opened = close * (1 + rng.gauss(0, 0.004))
        close = opened * (1 + rng.gauss(0.0004, 0.013))
        high = max(opened, close) * (1 + abs(rng.gauss(0, 0.005)))
        low = min(opened, close) * (1 - abs(rng.gauss(0, 0.005)))
        o, h, lo, c = (Decimal(f"{price:.2f}") for price in (opened, high, low, close))
        out.append(Bar(day, o, h, lo, c, 1000))
    return out


def _fires(name: str, bars: list[Bar], n: int) -> list[int]:
    """The days on which a part fires, the first being 0."""
    part = blocks.BLOCKS[name].make(n=n)
    return [day for day, bar in enumerate(bars) if part.see(bar, False)]


def _turns(up: list[bool | None], to: bool) -> list[int]:
    """The days the state becomes `to` from its opposite; an unknown day starts no turn."""
    return [n for n in range(1, len(up)) if up[n] is to and up[n - 1] is (not to)]


def _average(values: list[float], n: int, step: float) -> list[float]:
    """An average begun as the plain mean of its first n; only the days it is known."""
    out = [sum(values[:n]) / n]
    for value in values[n:]:
        out.append(out[-1] + step * (value - out[-1]))
    return out


def _ultimate(close: list[float]) -> list[bool | None]:
    """Whether the Ultimate RSI of 14 stands over its signal, None while not known."""
    hi = [max(close[n - 13 : n + 1]) for n in range(13, len(close))]
    lo = [min(close[n - 13 : n + 1]) for n in range(13, len(close))]
    moved = list[float]()
    for n in range(1, len(hi)):
        wide = hi[n] - lo[n]
        change = close[n + 13] - close[n + 12]
        moved.append(wide if hi[n] > hi[n - 1] else -wide if lo[n] < lo[n - 1] else change)
    up, size = _average(moved, 14, 1 / 14), _average([abs(d) for d in moved], 14, 1 / 14)
    u = [50 + 50 * a / b if b else 50.0 for a, b in zip(up, size, strict=True)]
    signal = _average(u, 14, 2 / 15)
    over = [v > s for v, s in zip(u[13:], signal, strict=True)]
    return [None] * (len(close) - len(over)) + over


def _kernel(close: list[float]) -> list[bool | None]:
    """Whether the kernel's mean of 27 closes rises, None while not known."""
    weights = [math.pow(1 + i * i / 1024, -8) for i in range(27)]
    y = [sum(w * close[n - i] for i, w in enumerate(weights)) for n in range(26, len(close))]
    return [None] * 27 + [now > was for was, now in zip(y, y[1:], strict=False)]


def _framed(name: str, entry: str, exit_: str) -> None:
    """The row is on SPY, long or cash, in the frame of the video rules."""
    assert name in {path.stem for path in card_rows.CARDS.glob("*.toml")}, f"no row {name}"
    row = card_rows.one(name)
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "next_open")
    raw = tomllib.loads((card_rows.CARDS / f"{name}.toml").read_text(encoding="utf-8"))
    assert (raw["entry"], raw["exit"], raw["prices"]) == (entry, exit_, "as_traded")
    assert (raw["filter"], raw["stop"]) == ("close_over_ema", "atr_ratchet")
    assert raw["params"]["filter"] == {"n": 200}
    assert raw["params"]["stop"] == {"n": 14, "k": "1.5", "step": 0}
    assert "code was not read" in raw["variant"]


def test_ultimate_rsi_and_the_kernel_turn_on_the_days_their_page_works_out() -> None:
    _framed("video_ultimate_rsi_14", "ultimate_rsi_turns_up", "ultimate_rsi_turns_down")
    _framed("video_kernel_27", "kernel_turns_up", "kernel_turns_down")
    assert VIDEO_KERNEL_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the list"
    for seed in range(4):
        bars = _bars(seed)
        close = [float(bar.close) for bar in bars]
        for to, way in ((True, "up"), (False, "down")):
            want = _turns(_ultimate(close), to)
            assert len(want) >= 3
            assert _fires(f"ultimate_rsi_turns_{way}", bars, 14) == want, f"rsi, {seed}"
            want = _turns(_kernel(close), to)
            assert len(want) >= 3
            assert _fires(f"kernel_turns_{way}", bars, 27) == want, f"kernel, {seed}"
