"""random_entry - how often random buys of the same lengths, on the same fund and in the same
trend, did as well as the strategy (RB-1154). Told beside an answer, never judged by.

A trade is an unbroken run of days one fund is held. Each draw gives every trade another buying
day of its fund, held as long and on the same side of the 200-day average. Costs are left out of
both, for both make the same number of trades."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab.rung_ci import DRAWS

Grid = NDArray[np.int64]
Line = NDArray[np.float64]
AVERAGE = 200  #: the days of the trend's average
SEED = 0  #: one fixed seed, so the same book is always told the same figure


def _sides(closes: Line) -> Grid:
    """Each day of one fund: 1 over its average at that close, 0 not over, -1 before it is known."""
    sides = np.full(len(closes), -1, dtype=np.int64)
    listed = np.flatnonzero(closes > 0)
    first = int(listed[0]) if len(listed) else len(closes)
    if len(closes) - first >= AVERAGE:
        means = np.lib.stride_tricks.sliding_window_view(closes[first:], AVERAGE).mean(axis=1)
        sides[first + AVERAGE - 1 :] = closes[first + AVERAGE - 1 :] > means
    return sides


def _trades(held: NDArray[np.bool_]) -> list[tuple[int, int, bool]]:
    """The buying day, the selling day (else the last) of each run held, and whether it was sold."""
    turns = np.diff(np.concatenate(([0], held.astype(np.int8), [0])))
    ends = np.flatnonzero(turns == -1)
    return [
        (int(buy), min(int(end), len(held) - 1), bool(end < len(held)))
        for buy, end in zip(np.flatnonzero(turns == 1), ends, strict=True)
    ]


def said(held: Grid, closes: Grid, fills: Grid | None) -> str:
    """The words for a book's shares held each day, a column a fund and the cash fund last, traded
    at its `fills` where it has one (0 for none that day), else at the closes."""
    rng = np.random.default_rng(SEED)
    drawn = np.zeros(DRAWS)
    own, count = 0.0, 0
    for line in range(closes.shape[1] - 1):
        trades = _trades(held[:, line] > 0)
        if not trades:
            continue
        close = closes[:, line].astype(np.float64)
        price = close if fills is None else np.where(fills[:, line] > 0, fills[:, line], close)
        sides = _sides(close)
        for buy, end, sold in trades:
            length = end - buy
            out = price if sold else close  #: a trade still held is valued at the close
            starts = np.flatnonzero(
                (price[: len(price) - length] > 0) & (sides[: len(price) - length] == sides[buy])
            )
            gains = out[starts + length] / price[starts] - 1
            own += float(out[end] / price[buy] - 1)
            drawn += gains[rng.integers(len(starts), size=DRAWS)]
            count += 1
    if not count:
        return "random entries: no trade"
    share = float(np.mean(drawn >= own))
    return f"random entries did as well in {share:.1%} of {DRAWS:,} draws"
