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

#: not the named author's own rule, and why (RB-741), by the board's name: a plain name of the
#: four is our daily form there; "<name> at month ends" is held on the author's month-end closes
DIFFERENT: dict[str, str] = {
    **dict.fromkeys(
        ("dual momentum", "ten-month average"),
        "decided daily; his month-end form is the 'at month ends' name",
    ),
    **dict.fromkeys(("trend blend", "trend blend at month ends"), "his sizes by risk, both ways"),
    "risk-balanced holding": "his is levered, on 36 months",
    "dual momentum at month ends": "his bonds are the US aggregate; ours, medium Treasuries",
    "dual_momentum": "each fund against itself, not his two share markets or bonds",
    "rsi2_pullback[length=4]": "his RSI is of 2 days",
    "rsi_mean_revert": "no author, our rule",
    "weekly_reversal_jegadeesh": "his ranks all US shares, long and short",
    "weinstein_stage": "his reads volume and bases in shares",
    "williams_r": "his buys in bull markets after a test whose confirmation is not given",
    "minervini_breakout": "his picks shares by base",
    "kell_breakout": "no primary text, intraday",
    "raschke_swing": "her entry is a buy stop in the day; her exit is not known",
}
