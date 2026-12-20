"""shuffled_search - THE SEARCH A WINNER CAME FROM, RUN AGAIN ON SHUFFLED HISTORY.

A row's winner is the best of many cells: every setting, every stop, on one line. Shuffling
one fixed setting (`lab/shuffle.py`) cannot say what the search itself finds in noise. So the
line's days are put in SEARCHES new orders, drawn as `shuffle` draws them and seeded by row
and line; each order has every cell run on it and the winner chosen as the board chooses
(`plateau.choose`, the best stop). The share is the searches, the real one among them, whose
winner's standard errors are the real winner's or more: a share that is often reached means
the search finds as much in noise. Pure: the caller hands in how a cell is judged on bars.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from typing import TypeVar

import numpy as np

from desk.store import Bar
from lab import cell, plateau
from lab.cell import Cell
from lab.plateau import Grid, Setting
from lab.rung import Verdict
from lab.shuffle import _history, _moves

SEARCHES = 200
SPA_DRAWS = 300  #: block-bootstrap resamples of the family's days
SPA_P = Decimal("0.05")  #: a best rule is believed only at a p-value under this
T = TypeVar("T")
Judge = Callable[[Cell, Sequence[Bar]], Verdict]
#: each stop's cells by setting: a stop's cells are a surface of their own
Stops = Mapping[str, Mapping[Setting, Cell]]


def share(row: str, grid: Grid, stops: Stops, bars: Sequence[Bar], judge: Judge) -> Decimal:
    """The searches whose winner is as good as the real one's, itself among them, over
    SEARCHES + 1; 1 for a real search with no standard errors to beat."""
    first = next(iter(next(iter(stops.values())).values()))
    own = _winner(grid, stops, bars, judge)
    if own is None:
        return Decimal(1)
    shown = cell.shown(first, bars)  #: only the cells' days are drawn (B3)
    moves = _moves(shown)
    seed = f"{row} {first.line.symbol} {first.line.venue}"
    as_good = 1  #: the real search
    for n in range(SEARCHES):
        order = _order(f"{seed} {n}", moves)
        got = _winner(grid, stops, _history(shown, order), judge)
        as_good += got is not None and got >= own
    return Decimal(as_good) / (SEARCHES + 1)


def _winner(grid: Grid, stops: Stops, bars: Sequence[Bar], judge: Judge) -> Decimal | None:
    """The best stop's plateau centre's standard errors on these bars."""
    found = [
        plateau.choose(grid, {s: judge(c, bars) for s, c in cells.items()}).verdict.t
        for cells in stops.values()
    ]
    scored = [t for t in found if t is not None]
    return max(scored, default=None)


def _order(seed: str, items: Sequence[T]) -> list[T]:
    """The items in an order drawn from the seed: sorted by their hashed places, so repeatable."""
    keyed = ((hashlib.sha256(f"{seed} {n}".encode()).digest(), n) for n in range(len(items)))
    return [items[n] for _, n in sorted(keyed)]


def superior(family: Sequence[Sequence[float]], holding: Sequence[float], seed: str) -> Decimal:
    """Hansen's superior predictive ability p-value: the chance a family's best rule beats
    simply holding by as many standard errors as it did, if none truly does. `family` is each
    rule's gain per period and `holding` the benchmark's over the same periods (the plain
    night for a night family). Studentised, block-bootstrapped over the whole family, each
    rule's mean recentred to zero unless it trails holding by a clear margin (Hansen 2005)."""
    n = len(holding)
    if n < 3:
        raise ValueError(f"the test needs at least 3 periods of holding, got {n}")
    held = np.asarray(holding, dtype=float)
    diffs = np.stack([np.asarray(rule, dtype=float) - held for rule in family])
    means = diffs.mean(axis=1)
    block = max(1, round(n ** (1 / 3)))
    draws = np.empty((SPA_DRAWS, len(family)))
    round_again = np.concatenate([diffs, diffs[:, :block]], axis=1)  # a block may wrap
    totals = np.pad(round_again.cumsum(axis=1), ((0, 0), (1, 0)))
    taken = np.full(len(range(0, n, block)), block)
    taken[-1] = n - block * (len(taken) - 1)  # the last block cut to n days
    for r in range(SPA_DRAWS):
        starts = np.array([_pick(f"{seed} {r} {b}", n) for b in range(0, n, block)])
        draws[r] = (totals[:, starts + taken] - totals[:, starts]).sum(axis=1) / n
    errors = np.sqrt(((draws - means) ** 2).mean(axis=0))
    errors[errors == 0] = np.inf
    floor = math.sqrt(2 * math.log(math.log(n)))
    kept = np.where(means <= -errors * floor, means, 0.0)
    best = max(float((means / errors).max()), 0.0)
    beaten = int((np.maximum(((draws - means + kept) / errors).max(axis=1), 0.0) >= best).sum())
    return Decimal(beaten + 1) / (SPA_DRAWS + 1)


def _pick(seed: str, n: int) -> int:
    """A place in 0..n-1 drawn from the seed, so repeatable."""
    return int.from_bytes(hashlib.sha256(seed.encode()).digest()[:8], "big") % n
