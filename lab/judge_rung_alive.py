"""judge_rung_alive - the alive rung: a market in which any line's price has not moved for a whole
year or more up to its last day is refused (a dead line flatters or hides figures). Placed sixth;
its answers fixed on pilot seeds 0-199 before it was written: died refused on 200, others passed."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.judge_rung_command import used


def lives(prices: NDArray[np.float64], marks: dict[str, float]) -> bool:
    """Every line (a row of sessions) moved in its last `sessions` moves; a hole is no still day."""
    tail = prices[:, -int(marks["sessions"]) - 1 :]
    return bool((np.nanmax(tail, axis=1) > np.nanmin(tail, axis=1)).all())


def holdings(h: Holdings, marks: dict[str, float], paper: bool = False) -> bool:
    """This rung asked of a strategy's closes: a close of nothing is a hole, never a still day. For
    a `paper` trial, only of the lines it `used`: a dead one it never held is refused alone."""
    closes = h.closes[:, used(h)] if paper else h.closes
    return lives(np.where(closes > 0, closes, np.nan).T, marks)


ALIVE = Rung("alive", (("sessions", 252.0),), lambda world, marks: lives(world.prices, marks))


def placed() -> Placed:
    """This rung in its place, its column frozen as the module says."""
    from lab.judge import PLANTED  #: the door's markets; the door imports this file

    return Placed(6, ALIVE, {w: Answer(w != "died", 1.0, 5) for w in PLANTED}, {"died": "alive"})
