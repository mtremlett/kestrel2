"""judge_rung_stress - the stress rung of the new ladder: a line held long through a true fall of
more than its mark in five sessions refuses the strategy; 20% of the capital lost in a named crash
stays the crash rung's (docs/lanes/rungs.md). Placed fifth, its column frozen in `placed()`."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import World

SESSIONS = 5  #: the sessions a fall is counted across


def stands(prices: NDArray[np.float64], held: NDArray[np.bool_], marks: dict[str, float]) -> bool:
    """No line (a row of sessions) held long into each of `SESSIONS` closes, a holding earning the
    move to the next close as the book's does, lost more than the mark; no price is no fall."""
    after = prices[:, SESSIONS:] / prices[:, :-SESSIONS]
    through = np.lib.stride_tricks.sliding_window_view(held[:, :-1], SESSIONS, axis=1).all(axis=2)
    return bool(np.fmin.reduce(after[through], initial=1.0) >= 1 - marks["most"])


def calm(world: World, marks: dict[str, float]) -> bool:
    """The stress rung's answer for a market: its strategy holds every line it is handed."""
    return stands(world.prices, np.ones(world.prices.shape, dtype=bool), marks)


STRESS = Rung("stress", (("most", 0.65),), calm)


def placed() -> Placed:
    """This rung, fifth, its answers fixed on pilot seeds 0-199 before it was written: the true fall
    refused on all 200 (its worst five sessions kept 28-32%), every other market passed on all 200
    (kept 61% or more) but `rare` on 199 (seed 22: 28% kept in a broad crash)."""
    from lab.judge import PLANTED  #: the door's markets; the door imports this file

    return Placed(5, STRESS, {w: Answer(w != "fall", 1.0, 5) for w in PLANTED}, {"fall": "stress"})


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's own holdings: its held lines' falls."""
    return stands(h.closes.T.astype(np.float64), h.held().T > 0, marks)
