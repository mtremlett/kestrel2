"""search_rule_risk_trend - F4 OF THE FROZEN STRATEGY LIST.

Trend with equal risk in each fund: at a month's end each of the nine risky funds has a share in
proportion to one over its swing of 252 daily changes, held only while its close is over its
ten-month average; a share not held is idle, never handed on (Clare and others 2012)."""

from __future__ import annotations

from datetime import date

import numpy as np

from lab.judge_strategies import KINDS, RISKY, Grid
from lab.search_sums import Shares, covariance, gains, month_average, monthly, swings
from lab.worlds import YEAR


def decide(closes: Grid, days: tuple[date, ...]) -> Shares:
    """A day by fund, the share of the account held after each close; a fund that did not move in a
    year has no share to give, and the answer is refused as no figure."""
    rising = closes > month_average(closes, days)
    swing = swings(covariance(gains(closes, 1), YEAR))

    def choose(day: int) -> Shares:
        """One over the swing, each as a part of the nine's, where rising."""
        held, calm = np.zeros(KINDS), 1 / swing[day, :RISKY]
        held[:RISKY] = calm / calm.sum() * rising[day, :RISKY]
        return held

    return monthly(days, YEAR, choose)
