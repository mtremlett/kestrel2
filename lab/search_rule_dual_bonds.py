"""search_rule_dual_bonds - F5 OF THE FROZEN STRATEGY LIST.

US or foreign shares, else bonds, with the brake: at a month's end, if VTI's 12-month gain beats
SHY's, all in the better of VTI and EFA over 12 months, otherwise all in IEF; times R10 at every
close (Antonacci 2014, IEF for his broad bond fund)."""

from __future__ import annotations

from datetime import date

import numpy as np

from lab.judge_strategies import KINDS, Grid
from lab.search_sums import FUND, Shares, braked, gains, monthly
from lab.worlds import YEAR


def decide(closes: Grid, days: tuple[date, ...]) -> Shares:
    """A day by fund, the share of the account held after each close."""
    year = gains(closes, YEAR)

    def choose(day: int) -> Shares:
        """The whole account in one fund; a tie of the two share funds is VTI's."""
        us, abroad, cash = year[day, [FUND["VTI"], FUND["EFA"], FUND["SHY"]]]
        shares = "VTI" if us >= abroad else "EFA"
        return np.asarray(np.eye(KINDS)[FUND[shares if us > cash else "IEF"]])

    return braked(closes, monthly(days, YEAR, choose))
