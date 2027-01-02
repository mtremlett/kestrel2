"""judge_rung_chance - the chance rung of the new ladder (root-blocker row 280): a strategy's
gain on a market passes only when what it holds beats the same holdings on the market's days in
shuffled order, so a market with no edge is refused. The days are shuffled in runs, each day's moves
measured in the swings of the days just before it: shuffled one by one and in plain moves, two
crashes let 14 no-edge markets in 200 through where 1 in 100 is chance (RB-1062). It votes for
real money, never for paper (RB-1092). Its column is frozen in `placed()`."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab import judge_book
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import Plant, World

CHANCED = {"none": Plant(None)} | {"edge-1.0": Plant(1.0)}
ORDERINGS = 200  #: the shuffled histories each market is set against
DRAW_SEED = 0  #: the shuffles' own seed, so an answer is lived again
RUN, BEFORE = 60, 20  #: the days kept together in a shuffle; those a day's usual size is read from


def plants() -> dict[str, Plant]:
    """The market with no edge, planted from here alone."""
    return {"none": CHANCED["none"]}


def swings(moves: NDArray[np.float64]) -> NDArray[np.float64]:
    """Each day's usual size: the mean move, up or down, of every line (a row) over the `BEFORE`
    days before it, so it is known that morning; the first day's is the second's, none is
    nothing."""
    size = np.abs(moves).mean(axis=0)
    summed, day = np.r_[0.0, np.cumsum(size)], np.maximum(np.arange(len(size)), 1)
    first = np.maximum(day - BEFORE, 0)
    usual = (summed[day] - summed[first]) / (day - first)
    return np.where(usual > 1e-12, usual, 1.0)


def shuffled(rng: np.random.Generator, days: int) -> NDArray[np.int64]:
    """The days in another order, those of each run of `RUN` together, the runs cut at a place of
    their own each time."""
    turned = (np.arange(days) + rng.integers(RUN)) % days
    runs = [turned[first : first + RUN] for first in range(0, days, RUN)]
    return np.concatenate([runs[i] for i in rng.permutation(len(runs))])


def stands(returns: NDArray[np.float64], marks: dict[str, float]) -> bool:
    """Passes only when the yesterday-sign rule's mean day over every line beats more than the
    mark's share of what the same signs earn on the days in shuffled order (every line shuffled
    alike, so a day keeps its lines)."""
    signs, moves = np.sign(returns[:, :-1]), (returns / swings(returns))[:, 1:]
    rng = np.random.default_rng(DRAW_SEED)
    got = float((signs * moves).mean())
    drawn = [(signs * moves[:, shuffled(rng, moves.shape[1])]).mean() for _ in range(ORDERINGS)]
    return float(np.mean(np.array(drawn) < got)) > marks["beaten"]


def chance(world: World, marks: dict[str, float]) -> bool:
    """A planted market's moves, judged by `stands`."""
    return stands(world.returns, marks)


def beaten(h: Holdings) -> float:
    """The share, 0 to 1, of shuffled histories a strategy's holdings beat: their gain beside the
    same holdings' gains on its days' moves in shuffled order, each measured in the swings before it
    (a close of nothing moves nothing),
    from the first day it holds anything (its days before, a look-back filling, bet nothing);
    each line counted by the share of the account it is asked, and holdings whose gain no order of
    days changes left to the market rung. A day a strategy trades at a price of its own
    (`Holdings.how`) is cut there: what it held the night before earns the move to that price, what
    it holds that night the move on to the close. The first buy's day has only that second part, and
    changes places with another day's in each shuffle: the night before was not the strategy's."""
    closes = np.where(h.closes > 0, h.closes, np.nan).astype(np.float64)
    fills = None if h.how is None else h.how.fills
    at = closes if fills is None else np.where(fills > 0, fills, closes)
    held = h.held()
    first = int(np.argmax(held.any(axis=1)))  #: a strategy holding nothing ever: all tied
    nights = np.nan_to_num(np.log(at[1:] / closes[:-1]))[first:]
    rest = np.nan_to_num(np.log(closes / at))[first:]  #: one more: the first buy's own day
    usual = swings(nights.T)[:, None]  #: a day's own moves, its night's and its day's, in one size
    nights, rest = nights / usual, rest / np.vstack([usual[:1], usual])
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
    drawn = [earned(shuffled(rng, days), int(places.integers(days + 1))) for _ in range(ORDERINGS)]
    tied = np.isclose(drawn, got, rtol=1e-9, atol=0.0)  #: an order no shuffle changes: a ride's
    return float(np.mean((np.array(drawn) < got) | tied))  #: the market rung's


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy: it beats more than the mark's share of its shuffles."""
    return beaten(h) > marks["beaten"]


CHANCE_RUNG = Rung("chance", (("beaten", 0.99),), chance, CHANCED)


def placed() -> Placed:
    """This rung, its place, its frozen answers and the market it owns: no edge refused on 97 of 100
    or more, 1 in 100 being chance and two spreads (seeds 0-599 let 10 through, 200-599 never seen
    before: 8 of 400); an edge passed on every one asked."""
    answers = {"none": Answer(False, 0.97, 100), "edge-1.0": Answer(True, 1.0, 10)}
    return Placed(9, CHANCE_RUNG, answers, dict.fromkeys(plants(), "chance"))
