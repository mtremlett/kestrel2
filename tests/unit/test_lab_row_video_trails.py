"""RB-1164: the last three of his ten video rules: AlphaTrend, Chandelier Exit, Trend Tracker."""

from __future__ import annotations

import random
import tomllib
from datetime import date
from decimal import Decimal

from desk import venues
from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_video_trails import VIDEO_TRAIL_BLOCKS

State = list[bool | None]


def _bars(seed: int, count: int) -> list[Bar]:
    """Made-up sessions: a random walk with its opens, highs and lows, the same every time."""
    rng = random.Random(seed)  # noqa: S311 - made-up prices, not a secret
    close, out = 100.0, list[Bar]()
    for day in venues.sessions("US", date(2015, 1, 2), date(2024, 12, 31))[:count]:
        opened = close * (1 + rng.gauss(0, 0.004))
        close = opened * (1 + rng.gauss(0.0004, 0.013))
        high = max(opened, close) * (1 + abs(rng.gauss(0, 0.005)))
        low = min(opened, close) * (1 - abs(rng.gauss(0, 0.005)))
        o, h, lo, c = (Decimal(f"{price:.2f}") for price in (opened, high, low, close))
        out.append(Bar(day, o, h, lo, c, rng.randrange(1000, 9000)))
    return out


def _fires(name: str, bars: list[Bar], **settings: object) -> list[int]:
    """The days on which a part fires, the first being 0."""
    part = blocks.BLOCKS[name].make(**settings)
    return [n for n, bar in enumerate(bars) if part.see(bar, False)]


def _turns(up: State, to: bool) -> list[int]:
    """The days the state becomes `to` from its opposite; an unknown day starts no turn."""
    return [n for n in range(1, len(up)) if up[n] is to and up[n - 1] is (not to)]


def _framed(name: str, entry: str, exit_: str) -> None:
    """The row is on SPY, long or cash, in the frame of the two video rules already on main."""
    assert name in {path.stem for path in card_rows.CARDS.glob("*.toml")}, f"no row {name}"
    row = card_rows.one(name)
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "next_open")
    raw = tomllib.loads((card_rows.CARDS / f"{name}.toml").read_text(encoding="utf-8"))
    assert (raw["entry"], raw["exit"]) == (entry, exit_)
    assert (raw["filter"], raw["stop"]) == ("close_over_ema", "atr_ratchet")
    assert raw["params"]["filter"] == {"n": 200}
    assert raw["params"]["stop"] == {"n": 14, "k": "1.5", "step": 0}


def _ranges(bars: list[Bar]) -> list[float]:
    """The true range of each day; the first has none, told as nothing."""
    pairs = zip(bars, bars[1:], strict=False)
    return [0.0] + [float(max(b.high, a.close) - min(b.low, a.close)) for a, b in pairs]


def _alphatrend(bars: list[Bar]) -> State:
    ranges, mean = _ranges(bars), [float(b.high + b.low + b.close) / 3 for b in bars]
    flow = [0.0]
    for n in range(1, len(bars)):
        sign = (mean[n] > mean[n - 1]) - (mean[n] < mean[n - 1])
        flow.append(sign * mean[n] * bars[n].volume)
    line, out, state = list[float](), State(), None
    for n, bar in enumerate(bars):
        if n >= 14:
            a, flows = sum(ranges[n - 13 : n + 1]) / 14, flow[n - 13 : n + 1]
            both, rose = sum(map(abs, flows)), sum(f for f in flows if f > 0)
            if not both or 100 * rose / both >= 50:
                line.append(max([float(bar.low) - a, *line[-1:]]))
            else:
                line.append(min([float(bar.high) + a, *line[-1:]]))
            if len(line) > 2 and line[-1] != line[-3]:
                state = line[-1] > line[-3]
        out.append(state)
    return out


def _chandelier(bars: list[Bar]) -> State:
    ranges, close = _ranges(bars), [float(b.close) for b in bars]
    out, state = State(), None
    atr = long = short = 0.0
    for n in range(len(bars)):
        if n >= 22:
            atr = sum(ranges[1:23]) / 22 if n == 22 else (atr * 21 + ranges[n]) / 22
            window = close[n - 21 : n + 1]
            up, down = max(window) - 3 * atr, min(window) + 3 * atr
            if n > 22:
                state = True if close[n] > short else False if close[n] < long else state
                up = max(up, long) if close[n - 1] > long else up
                down = min(down, short) if close[n - 1] < short else down
            long, short = up, down
        out.append(state)
    return out


def _tracker(bars: list[Bar]) -> State:
    close = [float(b.close) for b in bars]
    out, lines, side = State(), list[float](), True
    support = long = short = 0.0
    for n in range(len(bars)):
        if n >= 9:
            moves = [close[k] - close[k - 1] for k in range(n - 8, n + 1)]
            size = sum(map(abs, moves))
            weight = 2 / 3 * abs(sum(moves)) / size if size else 0.0
            support = close[n] if n == 9 else support + weight * (close[n] - support)
            up, down = support * 0.986, support * 1.014
            if n > 9:
                side = True if support > short else False if support < long else side
                up = max(up, long) if support > long else up
                down = min(down, short) if support < short else down
            long, short = up, down
            stop = long if side else short
            lines.append(stop * (1.007 if support > stop else 0.993))
        out.append(support > lines[-3] if len(lines) > 2 else None)
    return out


def test_alphatrend_chandelier_and_the_tracker_turn_on_the_days_their_page_works_out() -> None:
    _framed("video_alphatrend_14", "alphatrend_turns_up", "alphatrend_turns_down")
    _framed("video_chandelier_22", "chandelier_turns_up", "chandelier_turns_down")
    _framed("video_trend_tracker_2", "trend_tracker_turns_up", "trend_tracker_turns_down")
    assert set(VIDEO_TRAIL_BLOCKS) <= set(blocks.BLOCKS)
    for seed in range(4):
        bars = _bars(seed, 700)
        for to, way in ((True, "up"), (False, "down")):
            want = _turns(_alphatrend(bars), to)
            assert len(want) >= 3 and _fires(f"alphatrend_turns_{way}", bars, n=14) == want
            want = _turns(_chandelier(bars), to)
            assert len(want) >= 2 and _fires(f"chandelier_turns_{way}", bars, n=22, k=3) == want
            want = _turns(_tracker(bars), to)
            assert len(want) >= 3 and _fires(f"trend_tracker_turns_{way}", bars) == want
