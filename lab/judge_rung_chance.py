"""judge_rung_chance - the chance rung of the new ladder (root-blocker row 280): a strategy's
gain on a market passes only when it beats what the same strategy earns on the market's days shuffled, so a
market with no edge is refused. Its column is frozen in `placed()`."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import Plant, World

CHANCED = {"none": Plant(None), "edge-1.0": Plant(1.0)}
DRAWS = 200  #: the shuffled histories each market is set against
DRAW_SEED = 0  #: the shuffles' own seed, so an answer is lived again


def gain(returns: NDArray[np.float64]) -> float:
    """The yesterday-sign rule's mean day over every line: each move times yesterday's sign."""
    return float((np.sign(returns[:, :-1]) * returns[:, 1:]).mean())


def stands(returns: NDArray[np.float64], marks: dict[str, float]) -> bool:
    """Passes only when the gain beats more than the mark's share of the same rule's gains on the
    market's days in shuffled order (every line shuffled alike, so a day keeps its lines)."""
    rng = np.random.default_rng(DRAW_SEED)
    shuffled = [gain(returns[:, rng.permutation(returns.shape[1])]) for _ in range(DRAWS)]
    return float(np.mean(np.array(shuffled) < gain(returns))) > marks["beaten"]


def chance(world: World, marks: dict[str, float]) -> bool:
    """A planted market's moves, judged by `stands`."""
    return stands(world.returns, marks)


CHANCE_RUNG = Rung("chance", (("beaten", 0.99),), chance, CHANCED)


def placed() -> Placed:
    """This rung, its place, its frozen answers and the market it owns (pilot seeds 0-199: no edge
    refused on 186, 19 of the first 20; an edge passed on 200; a 0.95 mark let 41 through)."""
    answers = {"none": Answer(False, 0.9, 20), "edge-1.0": Answer(True, 1.0, 10)}
    return Placed(6, CHANCE_RUNG, answers, {"none": "chance"})
