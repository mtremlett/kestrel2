"""judge_rung_stress - the stress rung of the new ladder: a true fall of more than its mark inside
five sessions, while a line is held, however short the hold, refuses the strategy; 20% of the
capital lost in a named crash stays the crash rung's (docs/lanes/rungs.md). Placed fifth, its column
frozen in `placed()`."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab import judge_book
from lab.judge_holdings import Holdings
from lab.judge_rung import BOOK_PENCE, Answer, Placed, Rung
from lab.worlds import World

SESSIONS = 5  #: the most sessions a fall is counted across
FALL_HOLDS = range(1, SESSIONS + 1)  #: and every shorter hold: a night is enough (RB-1055)


def _least(
    before: NDArray[np.float64], after: NDArray[np.float64], held: NDArray[np.bool_], days: int
) -> float:
    """The least any line (a row of sessions) kept from a price before to the one beside it after,
    where it was held through `days` sessions from the first; no price is no fall."""
    through = np.lib.stride_tricks.sliding_window_view(held, days, axis=1).all(axis=2)
    n = min(through.shape[1], after.shape[1])
    share = after[:, :n] / before[:, :n]
    return float(np.fmin.reduce(share[through[:, :n]], initial=1.0))


def stands(prices: NDArray[np.float64], held: NDArray[np.bool_], marks: dict[str, float]) -> bool:
    """No line (a row of sessions) held long into each of up to `SESSIONS` closes, a holding earning
    the move to the next close as the book's does, lost more than the mark; no price is no fall."""
    return _closes(prices, held) >= 1 - marks["most"]


def _closes(prices: NDArray[np.float64], held: NDArray[np.bool_]) -> float:
    """The least a held line kept from a close to one of the next `SESSIONS`."""
    return min(_least(prices, prices[:, n:], held, n) for n in FALL_HOLDS)


def worst(h: Holdings) -> float:
    """The least a strategy's held lines kept over up to five sessions. One that says `how` it
    trades is charged on what its own book held: from its fill to a close and to the fill after it,
    from a close to a fill after it, and, while held on, from close to close. A stop's own price
    inside a day is not read."""
    closes = h.closes.T.astype(np.float64)
    if h.how is None:
        return _closes(closes, h.held().T > 0)
    held = np.array(h.book(BOOK_PENCE, judge_book.Costs()).held).T > 0
    fills = closes if h.how.fills is None else np.where(h.how.fills.T > 0, h.how.fills.T, closes)
    return min(
        kept
        for n in FALL_HOLDS
        for kept in (
            _least(fills, closes[:, n - 1 :], held, n),
            _least(fills, fills[:, n:], held, n),
            _least(closes, fills[:, n:], held, n),
            _least(closes, closes[:, n:], held, n + 1),
        )
    )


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
    """This rung asked of a strategy's own holdings: its held lines' falls, at its own fills."""
    return worst(h) >= 1 - marks["most"]
