"""The parabolic stop-and-reverse on whole arrays holds Wilder's plain walk."""

from fractions import Fraction

import numpy as np

from lab.grid_sar import parabolic_long


def _plain_walk(
    highs: list[Fraction],
    lows: list[Fraction],
    closes: list[Fraction],
    step: Fraction,
    ceiling: Fraction,
) -> list[bool]:
    """Walk Wilder's rule one bar at a time in exact fractions."""
    held = [False] * len(highs)
    if len(highs) < 2:
        return held
    long_side = closes[1] >= closes[0]
    stop = lows[0] if long_side else highs[0]
    extreme = highs[1] if long_side else lows[1]
    pace = step
    held[1] = long_side
    for bar in range(2, len(highs)):
        moved = stop + pace * (extreme - stop)
        if long_side:
            moved = min(moved, lows[bar - 1], lows[bar - 2])
            if lows[bar] < moved:
                long_side, stop, extreme, pace = False, extreme, lows[bar], step
            else:
                stop = moved
                if highs[bar] > extreme:
                    extreme, pace = highs[bar], min(pace + step, ceiling)
        else:
            moved = max(moved, highs[bar - 1], highs[bar - 2])
            if highs[bar] > moved:
                long_side, stop, extreme, pace = True, extreme, highs[bar], step
            else:
                stop = moved
                if lows[bar] < extreme:
                    extreme, pace = lows[bar], min(pace + step, ceiling)
        held[bar] = long_side
    return held


def test_the_parabolic_rule_on_whole_arrays_holds_the_plain_walk_and_reads_only_past_bars() -> None:
    """Nine settings hold the plain walk after every bar, and a cut walk answers alike."""
    rng = np.random.default_rng(833)
    closes_c = 10_000 + np.cumsum(rng.integers(-40, 41, size=1200))
    highs_c = closes_c + rng.integers(0, 30, size=1200)
    lows_c = closes_c - rng.integers(0, 30, size=1200)
    settings = [(s, c) for s in ("0.01", "0.02", "0.04") for c in ("0.1", "0.2", "0.3")]
    steps = np.array([float(s) for s, _ in settings])
    ceilings = np.array([float(c) for _, c in settings])
    h, lo, c = (a.astype(float) for a in (highs_c, lows_c, closes_c))
    whole = parabolic_long(h, lo, c, steps, ceilings)
    assert whole.shape == (1200, len(settings))
    highs = [Fraction(int(v)) for v in highs_c]
    lows = [Fraction(int(v)) for v in lows_c]
    closes = [Fraction(int(v)) for v in closes_c]
    for column, (step, ceiling) in enumerate(settings):
        plain = _plain_walk(highs, lows, closes, Fraction(step), Fraction(ceiling))
        assert whole[:, column].tolist() == plain, (step, ceiling)
        assert whole[:, column].any() and not whole[:, column].all(), (step, ceiling)
        assert not whole[0, column]
    for cut in (300, 777):
        part = parabolic_long(h[:cut], lo[:cut], c[:cut], steps, ceilings)
        assert (part == whole[:cut]).all(), cut
