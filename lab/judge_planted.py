"""judge_planted - THE PLANTED STRATEGY: one seed makes a 25-year market of one line, the daily
holdings of a strategy that buys and sells three times a year, and its daily book with every cost
paid by the desk's one book (`judge_book.run`).

The yearly Sharpe planted is the one left AFTER those costs: each held day pays the drift that
covers the costs of the round trips beside the Sharpe's own, so a planted 0.0 earns what it pays
away."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from lab import judge_book
from lab.worlds import SWING, YEAR

PERIOD, HELD = YEAR // 3, YEAR // 6  #: a round trip every 84 sessions, 42 of them held
PLANTED_YEARS = 25  #: the length the 12 Dec frozen rates were measured on
PLANTED_SESSIONS = PLANTED_YEARS * YEAR  #: the one home of a planted market's length
PLANTED_CAPITAL = 10_000_000  #: pence at the start: a hundred thousand pounds
GIVE_BACK = math.sqrt(2) - 1  #: of a held day's rise the unheld days give back, so the line's own
#: share leaves the planted Sharpe: a full give-back leaves root two times it (18 Dec blind review)
FIRST_CLOSE = 10_000  #: the line's first close in pence


@dataclass(frozen=True)
class PlantedMarket:
    """One line's closes, the strategy's weights each day, and its book after every cost."""

    closes: NDArray[np.int64]
    weights: NDArray[np.int64]
    book: judge_book.Book


def _drift(sharpe: float) -> float:
    """The extra move of a held day that leaves `sharpe` a year once the round trips are paid."""
    costs = judge_book.Costs()
    held_days = HELD * YEAR / PERIOD
    stake = judge_book.TAKEN / judge_book.FULL
    paid = YEAR / PERIOD * 2 * stake * (costs.commission_bp + costs.half_spread_bp)
    paid /= judge_book.FULL
    gain = (sharpe * stake * SWING * math.sqrt(held_days) + paid) / (stake * held_days)
    return (
        gain - SWING**2 / 2
    )  #: moves are logs: a day's simple return is its move plus half its square


def planted_market(seed: int, sharpe: float) -> PlantedMarket:
    """The market and book of `seed` whose strategy's yearly Sharpe after costs is `sharpe`."""
    held = np.arange(PLANTED_SESSIONS) % PERIOD < HELD
    weights = np.where(held, judge_book.TAKEN, 0).astype(np.int64)[:, None]
    yesterday = np.concatenate(([False], held[:-1]))
    moves = SWING * np.random.default_rng(seed).standard_normal(PLANTED_SESSIONS)
    rise = _drift(sharpe)
    moves += np.where(yesterday, rise, -GIVE_BACK * rise)  #: the unheld days give a part back
    closes = np.rint(FIRST_CLOSE * np.exp(np.cumsum(moves))).astype(np.int64)[:, None]
    return PlantedMarket(
        closes, weights, judge_book.run(closes, weights, PLANTED_CAPITAL, judge_book.Costs())
    )
