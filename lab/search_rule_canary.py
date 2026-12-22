"""search_rule_canary - F7 OF THE FROZEN STRATEGY LIST.

The early-warning switch: at a month's end each fund's momentum is 12 times its 1-month gain, 4
times its 3-month, twice its 6-month and its 12-month. EEM and IEF warn with a momentum under 0.
No warning: a quarter in each of the four risky funds of most momentum. One: a quarter in each of
the best two, half in defence. Two: all in defence, IEF or SHY (left idle), whichever has more
(Keller 2022's weights; Keller and Keuning 2018's switch)."""

from __future__ import annotations

from datetime import date

import numpy as np

from lab.judge_strategies import KINDS, RISKY, Grid
from lab.search_sums import FUND, Shares, gains, monthly

CANARY_WEIGHTS = {21: 12, 63: 4, 126: 2, 252: 1}  #: sessions of gain: its weight
CANARY_WARNERS = [FUND["EEM"], FUND["IEF"]]


def decide(closes: Grid, days: tuple[date, ...]) -> Shares:
    """A day by fund, the share of the account held after each close."""
    momentum = np.sum([w * gains(closes, n) for n, w in CANARY_WEIGHTS.items()], axis=0)

    def choose(day: int) -> Shares:
        """Ties to the fund listed first, so to IEF over SHY; IEF may be held both ways."""
        held, now = np.zeros(KINDS), momentum[day]
        warnings = int((now[CANARY_WARNERS] < 0).sum())
        held[np.argsort(-now[:RISKY], kind="stable")[: 4 - 2 * warnings]] = 0.25
        if now[FUND["IEF"]] >= now[FUND["SHY"]]:
            held[FUND["IEF"]] += warnings / 2
        return held

    return monthly(days, max(CANARY_WEIGHTS), choose)
