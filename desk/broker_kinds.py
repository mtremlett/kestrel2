"""broker_kinds - THE BROKER'S OWN WORDS FOR WHAT IS NO SHARE: a currency pair, gold or a
share-index contract, as the broker's history question carries it. It opens no connection and
makes none of them a line the desk trades."""

from __future__ import annotations

from typing import NamedTuple

from desk.history import CASH


class Kind(NamedTuple):
    """What to ask the broker for: its contract, what to show and the currency of the prices."""

    contract: tuple[object, ...]
    shows: str
    currency: str


CURRENCY_PAIRS = (
    "GBPUSD", "EURUSD", "USDJPY", "USDCHF", "USDCAD",
    "AUDUSD", "EURGBP", "EURJPY", "EURCHF", "AUDCAD",
)  # fmt: skip
#: Gold and the index contracts: the broker's kind and the currency of its prices.
GOLD_AND_INDICES = {
    "XAUUSD": ("CMDTY", "USD"),
    "IBDE40": ("CFD", "EUR"),
    "IBFR40": ("CFD", "EUR"),
    "IBGB100": ("CFD", "GBP"),
    "IBNL25": ("CFD", "EUR"),
}


def kind(name: str) -> Kind:
    """The broker's question for a name, by the middle price, for none of these reports trades.
    Any other name, a share's among them, is a ValueError naming it."""
    if name in CURRENCY_PAIRS:
        base, money, what, venue = name[:3], name[3:], "CASH", "IDEALPRO"
    elif name in GOLD_AND_INDICES:
        base, venue = name, "SMART"
        what, money = GOLD_AND_INDICES[name]
    else:
        raise ValueError(f"{name}: no currency pair, gold or index contract the desk knows")
    # the pound's is word for word CASH, the one the desk already asks
    contract = (CASH[0], base, what, *CASH[3:7], venue, CASH[8], money)
    return Kind(contract, "MIDPOINT", money)
