"""search_rule_permanent_trend - F1 OF THE FROZEN STRATEGY LIST.

Shares, long bonds and gold, each only while rising: at a month's end a quarter of the account in
each of VTI, TLT and GLD whose close is over its ten-month average. The last quarter is idle, as is
the quarter of any that is not (Browne's four parts, Faber's average)."""

from __future__ import annotations

from datetime import date

import numpy as np

from lab.judge_strategies import KINDS, Grid
from lab.search_sums import FUND, Shares, month_average, monthly

QUARTERED = [FUND["VTI"], FUND["TLT"], FUND["GLD"]]
QUARTER = 0.25


def decide(closes: Grid, days: tuple[date, ...]) -> Shares:
    """A day by fund, the share of the account held after each close."""
    rising = closes > month_average(closes, days)  #: never, before ten month ends

    def choose(day: int) -> Shares:
        """A quarter in each of the three that is rising."""
        held = np.zeros(KINDS)
        held[QUARTERED] = QUARTER * rising[day, QUARTERED]
        return held

    return monthly(days, 0, choose)
