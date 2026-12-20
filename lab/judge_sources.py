"""judge_sources - WHERE EACH OF THE EIGHT WAS PUBLISHED, AND WHERE ITS AUTHOR AND WE RUN IT.

Written before any result is seen, in the closed list's order."""

from __future__ import annotations

from dataclasses import dataclass

EVERY_CLOSE = "decided at every close, held from the next session"
MONTH_TURN = "decided at a month's last close, held from the next month's first session"


@dataclass(frozen=True)
class Source:
    """Where a strategy was published, where its author ran it, and where we run it."""

    author: str
    work: str
    year: int
    authors_market: str
    authors_timing: str
    our_market: str = "the ten broad kinds"

    @property
    def our_timing(self) -> str:
        """Where we run it: a month's last close if its author ran it at month-end, else daily."""
        return MONTH_TURN if self.authors_timing == "month-end" else EVERY_CLOSE


SOURCE_OF: dict[str, Source] = {
    "trend blend": Source(
        "Brian Hurst, Yao Hua Ooi and Lasse Pedersen",
        "A Century of Evidence on Trend-Following",
        2017,
        "futures across stocks, bonds, currencies and commodities",
        "month-end",
    ),
    "dual momentum": Source(
        "Gary Antonacci",
        "Dual Momentum Investing",
        2014,
        "US and other developed shares, and bonds",
        "month-end",
    ),
    "asset-class ranking": Source(
        "Mebane Faber",
        "A Quantitative Approach to Tactical Asset Allocation",
        2007,
        "US shares, foreign shares, bonds, commodities and property",
        "month-end",
    ),
    "ten-month average": Source(
        "Mebane Faber",
        "A Quantitative Approach to Tactical Asset Allocation",
        2007,
        "US shares, foreign shares, bonds, commodities and property",
        "month-end",
    ),
    "index pullback": Source(
        "Larry Connors and Cesar Alvarez",
        "Short Term Trading Strategies That Work",
        2008,
        "US shares and funds",
        "daily close",
    ),
    "month-end rebalancing flow": Source(
        "Erkko Etula, Kalle Rinne, Matti Suominen and Lauri Vaittinen",
        "Dash for Cash",
        2020,
        "US shares",
        "last days of the month",
    ),
    "risk-balanced holding": Source(
        "Clifford Asness, Andrea Frazzini and Lasse Pedersen",
        "Leverage Aversion and Risk Parity",
        2012,
        "US and world shares, bonds and commodities",
        "month-end",
    ),
    "turn of the month": Source(
        "Josef Lakonishok and Seymour Smidt",
        "Are Seasonal Anomalies Real?",
        1988,
        "the Dow Jones",
        "last session of a month and the first three of the next",
    ),
}
