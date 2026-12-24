"""judge_rung_costs - the costs rung of the new ladder: a tenth-size probe book passed only with a
gain above nothing at twice every cost. Its column is frozen in `placed()`."""

from __future__ import annotations

import numpy as np

from lab import judge_book, judge_costs
from lab.judge_holdings import Holdings
from lab.judge_rung import BOOK_PENCE, Answer, Placed, Rung
from lab.worlds import Plant, World

PROBE = 10  #: the tenth of a day's share the probe holds
#: edges that are 3 and 1.5 times the costs of the desk's table (its rate moved, they are set again)
COSTED = {"costs-3": Plant(7.2), "costs-1.5": Plant(3.95)}


def paid(world: World) -> judge_costs.Read:
    """The probe: a tenth of an equal share in each line that rose today, held tomorrow, as a book
    at the desk's one schedule of costs and again at twice every one (a tenth, so the account's own
    growth does not bend the straight line through the two)."""
    closes = np.round(world.prices.T * 100).astype(np.int64)
    rose = np.zeros(closes.shape, dtype=np.bool_)
    rose[1:] = closes[1:] > closes[:-1]
    weights = judge_book.take(rose, closes.shape[1]) // PROBE
    return judge_costs.read(closes, weights, BOOK_PENCE, judge_book.Costs())


def stands(read: judge_costs.Read, marks: dict[str, float]) -> bool:
    """Passes only a mean daily gain above the floor (nothing) with every cost doubled; the times
    costs could rise is `read.times`, shown beside it."""
    return read.doubled > marks["floor"]


def spares(world: World, marks: dict[str, float]) -> bool:
    """The probe's book, judged by `stands`."""
    return stands(paid(world), marks)


COSTS = Rung("costs", (("floor", 0.0),), spares, COSTED)


def placed() -> Placed:
    """This rung, its place, its frozen answers and the market it owns."""
    return Placed(
        1,
        COSTS,
        {"costs-3": Answer(True, 0.97, 200), "costs-1.5": Answer(False, 0.97, 200)},
        {"costs-1.5": "costs"},  #: an edge of one and a half times its costs, thinner than twice
    )


BOARD_ROW = ("planted-costs-3", COSTED["costs-3"])  #: the board's strategy: 3 times its costs


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's own holdings: its gain at twice every cost."""
    read = judge_costs.read(h.closes, h.held(), BOOK_PENCE, judge_book.Costs(), how=h.how)
    return read.doubled > marks["floor"]
