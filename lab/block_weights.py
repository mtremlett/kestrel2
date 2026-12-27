"""Weights by each fund's calm: one over the swing of its daily moves over a stated window.

A fund's swing is the spread (population standard deviation) of its last ``window`` daily
moves, each a close over the close before less one; history older than the window is never
read. Each fund weighs one over its swing, shared out so the weights sum to at most one,
each rounded down, so nothing is ever borrowed. A fund too short for the window, or with no
swing to read, is refused by its name: its weight cannot be told, never made up.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import ROUND_FLOOR, Context, Decimal

_DOWN = Context(rounding=ROUND_FLOOR)


def _swing(name: str, closes: Sequence[Decimal], window: int) -> Decimal:
    """The spread of a fund's last ``window`` daily moves; refused by name if not readable."""
    if len(closes) < window + 1:
        raise ValueError(f"{name}: {len(closes)} closes, the window needs {window + 1}")
    last = closes[-(window + 1) :]
    moves = [now / before - 1 for before, now in zip(last, last[1:], strict=False)]
    mean = sum(moves, Decimal(0)) / window
    spread = (sum(((m - mean) ** 2 for m in moves), Decimal(0)) / window).sqrt()
    if spread == 0:
        raise ValueError(f"{name}: no swing in its last {window} daily moves to weigh it by")
    return spread


def weights(closes: Mapping[str, Sequence[Decimal]], window: int) -> dict[str, Decimal]:
    """Each fund's weight, one over its swing over ``window`` daily moves, summing to <= 1."""
    if window < 2:
        raise ValueError(f"a window of {window} daily moves has no swing to read; at least 2")
    calm = {name: 1 / _swing(name, line, window) for name, line in closes.items()}
    total = sum(calm.values(), Decimal(0))
    return {name: _DOWN.divide(inverse, total) for name, inverse in calm.items()}
