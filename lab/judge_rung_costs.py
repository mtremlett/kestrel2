"""judge_rung_costs - THE COSTS RUNG: a tenth-size probe book passed only with a gain above nothing
at twice every cost; its column frozen before the rung."""

from __future__ import annotations

import numpy as np

from lab import judge_book, judge_costs
from lab.judge_rung import ACCOUNT_PENCE, Answer, Column, Rung, Said
from lab.worlds import Plant, World

PROBE = 10  #: the tenth of a day's share the probe holds
COSTED = {"costs-3": Plant(4.4), "costs-1.5": Plant(2.2)}  #: edges that are 3 and 1.5 times costs


def paid(world: World) -> judge_costs.Read:
    """A tenth of a share in each line that rose today, at the desk's costs and at twice."""
    closes = np.round(world.prices.T * 100).astype(np.int64)
    rose = np.zeros(closes.shape, dtype=np.bool_)
    rose[1:] = closes[1:] > closes[:-1]
    weights = judge_book.take(rose, closes.shape[1]) // PROBE
    return judge_costs.read(closes, weights, ACCOUNT_PENCE, judge_book.Costs())


def spares(world: World, marks: dict[str, float]) -> bool:
    """Passes only a mean daily gain above the floor with every cost doubled."""
    return paid(world).doubled > marks["floor"]


COSTS = Rung("costs", (("floor", 0.0),), spares, COSTED)
COSTS_COLUMN: Column = (
    COSTS.marks,
    {"costs-3": Answer(True, 0.97, 200), "costs-1.5": Answer(False, 0.97, 200)},
)


def says() -> Said:
    """First rung; the edge of 1.5 times its costs is the market it alone refuses."""
    return Said(1, COSTS, COSTS_COLUMN, {"costs-1.5": "costs"})
