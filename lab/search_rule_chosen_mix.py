"""search_rule_chosen_mix - F9 OF THE FROZEN STRATEGY LIST.

Shares, bonds and gold, weights chosen monthly: at a month's end the weights in VTI, IEF and GLD of
most expected gain over the next 21 sessions, idle cash at SHY's last 21-session gain, less 0.10% of
each pound traded from last month's choice. Limits: the whole account, a 7% swing on the covariance
of 11 daily changes, and a mix within 1.0 of 50/30/20 in all (Boyd and others 2026, 2.4, "Simple
Markowitz"). Every 1% step is tried."""

from __future__ import annotations

from datetime import date

import numpy as np
from numpy.typing import NDArray

from lab.judge_strategies import KINDS, Grid
from lab.search_sums import FUND, Shares, covariance, fading, gains, half_life, monthly
from lab.worlds import YEAR

Mixes = NDArray[np.int64]  #: whole per cents of the account in VTI, IEF and GLD
CHOSEN = [FUND["VTI"], FUND["IEF"], FUND["GLD"]]
CHOSEN_BASE = np.array([5, 3, 2])  #: tenths of the mix; the mix may be 10 tenths from it in all
CHOSEN_SWING, CHOSEN_LOOK, CHOSEN_AHEAD, CHOSEN_COST = 0.07, 11, 21, 0.001
LEVEL = 1e-12  #: gains this close are a tie


def mixes() -> Mixes:
    """Every 1% step inside the account and near enough the base mix, most VTI first, then IEF,
    then GLD: the order a tie is settled in."""
    every = np.mgrid[0:101, 0:101, 0:101].reshape(3, -1).T[::-1]
    placed = every.sum(axis=1)
    apart = np.abs(10 * every - placed[:, None] * CHOSEN_BASE).sum(axis=1)
    return np.asarray(every[(placed <= 100) & (apart <= 10 * placed)], dtype=np.int64)


def best(every: Mixes, gain: Shares, cash: float, risk: Shares, now: Mixes) -> Mixes:
    """The mix of most expected gain after the cost of trading from `now`, inside the swing limit;
    a tie goes to the smaller trade, then to the first in order. Holding nothing always may."""
    shares, traded = every / 100, np.abs(every - now).sum(axis=1)
    worth = shares @ (gain - cash) + cash - CHOSEN_COST * traded / 100
    rough = (shares @ risk * shares).sum(axis=1) > CHOSEN_SWING**2 + LEVEL
    worth[rough] = -np.inf
    level = np.flatnonzero(worth >= worth.max() - LEVEL)
    return np.asarray(every[level[np.argmin(traded[level])]], dtype=np.int64)


def decide(closes: Grid, days: tuple[date, ...]) -> Shares:
    """A day by fund, the share of the account held after each close."""
    moves, cash = gains(closes, 1)[:, CHOSEN], gains(closes, CHOSEN_AHEAD)[:, -1]
    outlook = fading(moves, half_life(YEAR)) * CHOSEN_AHEAD
    risk, every = covariance(moves, CHOSEN_LOOK), mixes()
    chosen = [np.zeros(3, dtype=np.int64)]  #: each month's; before the first, nothing is held

    def choose(day: int) -> Shares:
        """This month's mix, traded from last month's."""
        chosen.append(best(every, outlook[day], float(cash[day]), risk[day], chosen[-1]))
        held = np.zeros(KINDS)
        held[CHOSEN] = chosen[-1] / 100
        return held

    return monthly(days, YEAR, choose)
