"""The z-score mean reversion on whole arrays: in when the close is far enough under its average."""

from decimal import Decimal

import numpy as np

from lab.grid import Bools, Prices, _late, _sure, _windows


def _beyond(p: Prices, n: int, level: Decimal, under: bool) -> Bools:
    """After each bar, whether the close stands further from its `n`-bar average, on the side
    given, than `level` standard deviations: n d^2 over level^2 times the squares about the sum,
    cross-multiplied whole, and the sign of every comparison trusted or refused."""
    window = _windows(p.close, n)
    close, total = window[:, -1], window.sum(axis=1)
    pull = total - n * close  #: n times how far the close is under the average
    pull = pull if under else -pull
    sure = _sure(p, pull, total + n * close) > 0
    top, bottom = (level * level).as_integer_ratio()
    left = bottom * n * pull * pull
    right = top * ((n * window - total[:, None]) ** 2).sum(axis=1)
    far = _sure(p, left - right, left + right, np.maximum(left, right)) > 0
    return _late(n - 1, sure & far, len(p.close))


def z_score(p: Prices, n: int, entry: Decimal, leave: Decimal) -> Bools:
    """Whether the rule is in the market after each bar: in on a close more than `-entry`
    deviations under its `n`-bar average, out on one over `leave` deviations above it."""
    buy, sell = _beyond(p, n, entry, under=True), _beyond(p, n, leave, under=False)
    holding, out = False, []
    for low, high in zip(buy.tolist(), sell.tolist(), strict=True):
        holding = (holding and not high) or (not holding and low)
        out.append(holding)
    return np.array(out, dtype=np.bool_)
