"""judge_rung_alive - the alive rung: a market with any line unmoved for a whole year up to its last
day is refused, for a line stopped for good flattens a strategy's figures. Placed fifth, frozen."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import YEAR, Plant, World

LIVING = {"died": Plant(None, fault="died"), "alive-none": Plant(None)}
LIVING |= {"alive-edge": Plant(1.0), "alive-fall": Plant(None, fault="fall")}  #: a true 70% fall


def lives(prices: NDArray[np.float64] | NDArray[np.int64], marks: dict[str, float]) -> bool:
    """Every line (a row of prices by session) moved at least once in its last `still` sessions."""
    last = prices[:, -int(marks["still"]) :]
    return bool((last.max(axis=1) > last.min(axis=1)).all())


def alive(world: World, marks: dict[str, float]) -> bool:
    """The alive rung's answer for a market: its lines' prices."""
    return lives(world.prices, marks)


ALIVE = Rung("alive", (("still", float(YEAR)),), alive, LIVING)


def placed() -> Placed:
    """This rung in its place, its answers fixed beforehand (exact, so every seed), its market."""
    answers = {w: Answer(w != "died", 1.0, 3) for w in LIVING}
    return Placed(5, ALIVE, answers, {"died": "alive"})
