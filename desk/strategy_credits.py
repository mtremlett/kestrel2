"""strategy_credits - WHOSE SIGNAL each of the five traded strategies is, apart from the desk's
own stop (RB-489): author, source and signal as the strategies' own notes give them."""

from typing import NamedTuple

OWN_STOP = (
    "the desk's own stop"  #: the exit the desk adds itself, whoever's signal opened the trade
)


class Credit(NamedTuple):
    """One strategy's author, where it is published, and its signal in a few words."""

    author: str
    source: str
    signal: str


CREDITS: dict[str, Credit] = {
    "rsi2_pullback": Credit(
        "Connors",
        "Short Term Trading Strategies That Work, 2008",
        "buy a 2-day RSI under 5 above the 200-day average",
    ),
    "bollinger_pullback": Credit(
        "Bollinger", "Bollinger bands, 20 days and 2 deviations", "buy a close under the lower band"
    ),
    "breakout_20_10": Credit(
        "Faith", "Way of the Turtle, 2007, system 1", "buy a close over the 20-day high"
    ),
    "trend_50_200": Credit(
        "the 50/200-day cross", "the textbook moving-average cross", "buy the 50-day over the 200"
    ),
    "supertrend_10_3": Credit(
        "Seban", "Supertrend, 10 days and 3 times the average true range", "buy over the upper band"
    ),
}


def said(strategy: str) -> str:
    """The author's signal, then the desk's own stop; empty for a strategy not credited."""
    credit = CREDITS.get(strategy)
    if credit is None:
        return ""
    return f" · {credit.author}'s signal ({credit.source}): {credit.signal}, then {OWN_STOP}"
