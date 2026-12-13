"""worlds - THE WORLD MAKER: one seed makes one market in memory: ten linked lines,
20 years, two falls (2008, 2020), ONE planted answer: an edge, none, or only the market's ride."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

LINES, SESSIONS, YEAR = 10, 20 * 252, 252  #: lines, sessions (2006-2025), a year's sessions
SWING, LINK, RIDE = 0.01, 0.5, 0.4  #: a calm day's swing, the lines' link, the ride's Sharpe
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
    """The market of one seed: a day's move is its swing times a draw shared by the lines (`LINK`
    of its variance) and one of its own; an edge adds a yesterday-sign rule's Sharpe."""
    rng = np.random.default_rng(seed)
    swing, drift = np.full(SESSIONS, SWING), np.zeros(SESSIONS)
    shared = rng.standard_normal(SESSIONS)
    for first, length, times, daily in FALLS:  #: a fall's lines sum to its drift whatever the seed
        swing[first : first + length], drift[first : first + length] = SWING * times, daily
        shared[first : first + length] -= shared[first : first + length].mean()
    z = np.sqrt(LINK) * shared + np.sqrt(1 - LINK) * rng.standard_normal((LINES, SESSIONS))
    z += (RIDE if plant.ride else 0) / np.sqrt(YEAR)
    for t in range(1, SESSIONS if plant.edge else 0):
        z[:, t] += plant.edge / np.sqrt(YEAR) * np.sign(z[:, t - 1])
    return World(z * swing + drift, swing, tuple((f, f + n) for f, n, *_ in FALLS))
