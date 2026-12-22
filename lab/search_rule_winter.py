"""search_rule_winter - F2 OF THE FROZEN STRATEGY LIST.

Winter shares, with the brake: half VTI and half EWU from October's last session to April's last,
idle otherwise, times R10 on the pair at every close (Bouman and Jacobsen's months)."""

from __future__ import annotations

from datetime import date

import numpy as np

from lab.judge_strategies import KINDS, Grid
from lab.search_sums import FUND, Shares, braked, monthly

WINTER_PAIR = [FUND["VTI"], FUND["EWU"]]
WINTER_ENDS = (10, 11, 12, 1, 2, 3)  #: the months at whose last session the pair is held on


def decide(closes: Grid, days: tuple[date, ...]) -> Shares:
    """A day by fund, the share of the account held after each close."""

    def choose(day: int) -> Shares:
        """Half in each of the pair at a winter month's end; at April's, nothing."""
        held = np.zeros(KINDS)
        held[WINTER_PAIR] = 0.5 * (days[day].month in WINTER_ENDS)
        return held

    return braked(closes, monthly(days, 0, choose))
