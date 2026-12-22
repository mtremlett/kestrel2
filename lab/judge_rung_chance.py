"""judge_rung_chance - the chance rung of the new ladder (root-blocker row 280): a strategy's
gain on a market passes only when it beats what it earns on the market's days shuffled, so a market
with no edge is refused. On paper a no is told and never refuses (RB-505). Its column is
frozen in `placed()`."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab import judge_book
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import Plant, World

CHANCED = {"none": Plant(None)} | {"edge-1.0": Plant(1.0)}
ORDERINGS = 2_000  #: the shuffled histories each market is set against (his 22 Dec; 200 before)
DRAW_SEED = 0  #: the shuffles' own seed, so an answer is lived again


def plants() -> dict[str, Plant]:
    """The market with no edge, planted from here alone."""
    return {"none": CHANCED["none"]}


def gain(returns: NDArray[np.float64]) -> float:
    """The yesterday-sign rule's mean day over every line: each move times yesterday's sign."""
    return float((np.sign(returns[:, :-1]) * returns[:, 1:]).mean())


def stands(returns: NDArray[np.float64], marks: dict[str, float]) -> bool:
    """Passes only when the gain beats more than the mark's share of the same rule's gains on the
    market's days in shuffled order (every line shuffled alike, so a day keeps its lines)."""
    rng = np.random.default_rng(DRAW_SEED)
    shuffled = [gain(returns[:, rng.permutation(returns.shape[1])]) for _ in range(ORDERINGS)]
    return float(np.mean(np.array(shuffled) < gain(returns))) > marks["beaten"]


def chance(world: World, marks: dict[str, float]) -> bool:
    """A planted market's moves, judged by `stands`."""
    return stands(world.returns, marks)


def beaten(h: Holdings) -> float:
    """The share, 0 to 1, of shuffled histories a strategy's holdings beat: their gain beside the
    same holdings' gains on its days' moves in shuffled order (a close of nothing moves nothing),
    from the first day it holds anything (its days before, a look-back filling, bet nothing);
    each line counted by the share of the account it is asked, and holdings whose gain no order of
    days changes left to the market rung. A day a strategy trades at a price of its own
    (`Holdings.how`) is cut there: what it held the night before earns the move to that price, what
    it holds that night the move on to the close. The first buy's day has only that second part, and
    changes places with another day's in each shuffle: the night before was not the strategy's."""
    closes = np.where(h.closes > 0, h.closes, np.nan).astype(np.float64)
    if h.how is not None and h.how.stops is not None:
        raise ValueError(f"{h.name}: chance cannot price a stop that rests through the day")
    fills = None if h.how is None else h.how.fills
    at = closes if fills is None else np.where(fills > 0, fills, closes)
    held = h.held()
    first = int(np.argmax(held.any(axis=1)))  #: a strategy holding nothing ever: all tied
    nights = np.nan_to_num(np.log(at[1:] / closes[:-1]))[first:]
    rest = np.nan_to_num(np.log(closes / at))[first:]  #: one more: the first buy's own day
    before, after = held[first:-1] / judge_book.FULL, held[first:] / judge_book.FULL

    def earned(order: NDArray[np.int64], place: int) -> float:
        """The holdings' mean day on the days' moves in this order, the first buy's own at `place`
        and the day that stood there first."""
        days = np.r_[0, order + 1]
        days[[0, place]] = days[[place, 0]]
        return float((before * nights[order]).mean() + (after * rest[days]).sum() / before.size)

    rng, places = np.random.default_rng(DRAW_SEED), np.random.default_rng([DRAW_SEED, 1])
    days = len(nights)
    got = earned(np.arange(days), 0)
    shuffled = [
        earned(rng.permutation(days), int(places.integers(days + 1))) for _ in range(ORDERINGS)
    ]
    tied = np.isclose(shuffled, got, rtol=1e-9, atol=0.0)  #: an order no shuffle changes: a ride's
    return float(np.mean((np.array(shuffled) < got) | tied))  #: the market rung's


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy: it beats more than the mark's share of its shuffles."""
    return beaten(h) > marks["beaten"]


CHANCE_RUNG = Rung("chance", (("beaten", 0.99),), chance, CHANCED)


def placed() -> Placed:
    """This rung, its place, its frozen answers and the market it owns (pilot seeds 0-199: no edge
    refused on 186, 19 of the first 20; an edge passed on 200; a 0.95 mark let 41 through)."""
    answers = {"none": Answer(False, 0.9, 20), "edge-1.0": Answer(True, 1.0, 10)}
    return Placed(9, CHANCE_RUNG, answers, dict.fromkeys(plants(), "chance"))
