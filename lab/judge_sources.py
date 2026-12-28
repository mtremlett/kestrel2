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
    authors_years: tuple[int, int]
    authors_series: str
    authors_place: str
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
        (1880, 2013),
        "67 markets in futures and the like, in four asset classes",
        "the data section and its summary table",
    ),
    "dual momentum": Source(
        "Gary Antonacci",
        "Dual Momentum Investing",
        2014,
        "US and other developed shares, and bonds",
        "month-end",
        (1974, 2013),
        "the S&P 500, the world shares index outside the US, and US bonds",
        "the chapter on global equities momentum, its results table",
    ),
    "asset-class ranking": Source(
        "Mebane Faber",
        "A Quantitative Approach to Tactical Asset Allocation",
        2007,
        "US shares, foreign shares, bonds, commodities and property",
        "month-end",
        (1973, 2005),
        "S&P 500, MSCI EAFE, 10-year Treasury, GSCI and NAREIT",
        "the section on the tactical allocation tests, its results table",
    ),
    "ten-month average": Source(
        "Mebane Faber",
        "A Quantitative Approach to Tactical Asset Allocation",
        2007,
        "US shares, foreign shares, bonds, commodities and property",
        "month-end",
        (1901, 2005),
        "the S&P 500 total return",
        "the section on the timing model, its first results table",
    ),
    "index pullback": Source(
        "Larry Connors and Cesar Alvarez",
        "Short Term Trading Strategies That Work",
        2008,
        "US shares and funds",
        "daily close",
        (1995, 2007),
        "US shares, tested one by one",
        "the chapter on the two-period RSI, its results tables",
    ),
    "month-end rebalancing flow": Source(
        "Erkko Etula, Kalle Rinne, Matti Suominen and Lauri Vaittinen",
        "Dash for Cash",
        2020,
        "US shares",
        "last days of the month",
        (1993, 2016),
        "US share index futures and funds",
        "the section on returns in the last days of the month",
    ),
    "risk-balanced holding": Source(
        "Clifford Asness, Andrea Frazzini and Lasse Pedersen",
        "Leverage Aversion and Risk Parity",
        2012,
        "US and world shares, bonds and commodities",
        "month-end",
        (1926, 2010),
        "US shares and bonds, and 20 other countries, bonds and commodities",
        "the section on the risk parity portfolios, its results table",
    ),
    "turn of the month": Source(
        "Josef Lakonishok and Seymour Smidt",
        "Are Seasonal Anomalies Real?",
        1988,
        "the Dow Jones",
        "last session of a month and the first three of the next",
        (1897, 1986),
        "the Dow Jones Industrial Average daily",
        "table 1, the daily returns around the turn of the month",
    ),
}

#: not the named author's own rule, and why (RB-741), by the board's name: a plain name of the
#: four is our daily form there; "<name> at month ends" is held on the author's month-end closes
DIFFERENT: dict[str, str] = {
    **dict.fromkeys(("dual momentum", "ten-month average"), "daily; his is 'at month ends'"),
    **dict.fromkeys(
        ("trend blend", "trend blend at month ends"),
        "his is geared to a set risk; ours borrows nothing",
    ),
    "risk-balanced holding": "his is levered; ours borrows nothing",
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
