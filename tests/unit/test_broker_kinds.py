"""The broker's own words for what is no share: currency pairs, gold and share-index contracts."""

from __future__ import annotations

import pytest

from desk import broker_kinds
from desk.history import CASH


def test_a_pair_gold_and_an_index_contract_are_named_as_the_broker_asks_and_a_stranger_is_refused() -> (  # noqa: E501
    None
):
    """Each in its own currency and by its middle price, for none reports trades; the pound pair is
    the one the desk already asks; a share and an unknown name are refused by name."""
    pound = broker_kinds.kind("GBPUSD")
    assert (pound.contract, pound.shows, pound.currency) == (CASH, "MIDPOINT", "USD")
    pairs = "EURUSD USDJPY USDCHF USDCAD AUDUSD EURGBP EURJPY EURCHF AUDCAD".split()
    for name in pairs:
        contract, shows, currency = broker_kinds.kind(name)
        assert (contract[1], contract[2], contract[7]) == (name[:3], "CASH", "IDEALPRO")
        assert (contract[-1], currency, shows) == (name[3:], name[3:], "MIDPOINT")
    others = {"IBDE40": ("CFD", "EUR"), "IBFR40": ("CFD", "EUR"), "IBGB100": ("CFD", "GBP")}
    others |= {"IBNL25": ("CFD", "EUR"), "XAUUSD": ("CMDTY", "USD")}
    for name, (what, money) in others.items():
        contract, shows, currency = broker_kinds.kind(name)
        assert (contract[1], contract[2], contract[7]) == (name, what, "SMART")
        assert (contract[-1], currency, shows) == (money, money, "MIDPOINT")
    for stranger in ("AAPL", "EURXXX"):
        with pytest.raises(ValueError, match=stranger):
            broker_kinds.kind(stranger)
