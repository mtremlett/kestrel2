"""judge_rung_alive - the alive rung: a market in which any line's price has not moved for a whole
year or more up to its last day is refused, and so is one whose line stood still that long at any
time while it was held (a dead line flatters or hides figures; RB-1060). Placed sixth; its answers
fixed on pilot seeds 0-199 before it was written: died refused on 200, others passed."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung


def _spells(line: NDArray[np.float64]) -> list[tuple[int, int, int]]:
    """Each run of one price in a line: its first session, its last, and the moves of nothing in it;
    a hole is no still day, and a price the same after it goes on with the run."""
    days = np.flatnonzero(~np.isnan(line))
    if not len(days):
        return []
    turns = np.flatnonzero(np.diff(line[days]) != 0)
    firsts, lasts = np.r_[0, turns + 1], np.r_[turns, len(days) - 1]
    return [(int(days[a]), int(days[b]), int(b - a)) for a, b in zip(firsts, lasts, strict=True)]


def still(prices: NDArray[np.float64], held: NDArray[np.bool_], marks: dict[str, float]) -> int:
    """How many lines (a row of sessions) stood still through the mark's moves: over its last ones,
    held or not, or in any run of one price it was `held` on a day of."""
    most = int(marks["sessions"])
    tail = prices[:, -most - 1 :]
    dead = ~(np.nanmax(tail, axis=1) > np.nanmin(tail, axis=1))
    for i, line in enumerate(prices):
        dead[i] |= any(n >= most and held[i, a : b + 1].any() for a, b, n in _spells(line))
    return int(dead.sum())


def lives(prices: NDArray[np.float64], marks: dict[str, float]) -> bool:
    """Every line of a market, each held all along, moved within any `sessions` moves."""
    return still(prices, np.ones(prices.shape, dtype=bool), marks) == 0


def stopped(h: Holdings, marks: dict[str, float]) -> int:
    """A strategy's funds that stood still in the whole history it is held for; a close of nothing
    is a hole, never a still day."""
    h = h.whole
    return still(np.where(h.closes > 0, h.closes, np.nan).T, h.held().T > 0, marks)


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's closes, on the days it holds each fund."""
    return stopped(h, marks) == 0


ALIVE = Rung("alive", (("sessions", 252.0),), lambda world, marks: lives(world.prices, marks))


def placed() -> Placed:
    """This rung in its place, its column frozen as the module says."""
    from lab.judge import PLANTED  #: the door's markets; the door imports this file

    return Placed(6, ALIVE, {w: Answer(w != "died", 1.0, 5) for w in PLANTED}, {"died": "alive"})
