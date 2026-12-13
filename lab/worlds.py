"""worlds - THE WORLD MAKER (rung by rung, 1a): one seed makes one market in memory whose right
answer is known. Ten linked lines of 20 years' sessions swing as shares do, a fall in 2008 and
one in 2020 among them, and ONE thing is planted: an edge (a yearly Sharpe, in the day's own
swing), none, or only the market's ride. Nothing is read from disk, the store or the clock."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

LINES, SESSIONS, YEAR = 10, 20 * 252, 252  #: lines, sessions (2006-2025), a year's sessions
SWING, LINK, RIDE = 0.01, 0.5, 0.4  #: a calm day's swing, the lines' link, the ride's Sharpe
#: the two falls: first session, sessions, swing times, daily drift (2008-09 and 2020-02)
FALLS = ((2 * YEAR + 170, 120, 3.0, -0.0065), (14 * YEAR + 35, 23, 4.0, -0.025))


@dataclass(frozen=True)
class Plant:
    """The one thing planted: an edge's yearly Sharpe, or None; `ride` plants the market's rise."""

    edge: float | None
    ride: bool = False

    def __post_init__(self) -> None:
        """One thing only: an edge and the ride together would plant two."""
        if self.edge and self.ride:
            raise ValueError("a world plants an edge or the ride, never both")


@dataclass(frozen=True)
class World:
    """Ten lines' daily moves (log), each session's swing, and where each fall's sessions lie."""

    returns: NDArray[np.float64]
    swing: NDArray[np.float64]
    falls: tuple[tuple[int, int], ...]


def make(seed: int, plant: Plant) -> World:
    """The market of one seed. A day's move is its swing times a draw shared by the lines (`LINK`
    of its variance) and one of its own; an edge adds, to each line, a yesterday-sign rule's Sharpe
    in the day's own swing; the ride adds the same to the draw, whatever the rule."""
    rng = np.random.default_rng(seed)
    swing, drift = np.full(SESSIONS, SWING), np.zeros(SESSIONS)
    for first, length, times, daily in FALLS:
        swing[first : first + length], drift[first : first + length] = SWING * times, daily
    shared = rng.standard_normal(SESSIONS)
    for first, length, *_ in FALLS:  #: a fall's lines sum to its drift whatever the seed
        shared[first : first + length] -= shared[first : first + length].mean()
    own = rng.standard_normal((LINES, SESSIONS))
    z = np.sqrt(LINK) * shared + np.sqrt(1 - LINK) * own
    step = (RIDE if plant.ride else 0) / np.sqrt(YEAR)
    z += step
    edge = (plant.edge or 0.0) / np.sqrt(YEAR)
    for t in range(1, SESSIONS if edge else 0):  #: each day's sign is the one it was made
        z[:, t] += edge * np.sign(z[:, t - 1])
    falls = tuple((first, first + length) for first, length, *_ in FALLS)
    return World(z * swing + drift, swing, falls)
