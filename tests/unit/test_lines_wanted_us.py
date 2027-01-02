"""The American shares wanted on paper (RB-1128): listed with their facts, never tradable."""

import pytest

from desk import lines_wanted
from desk.lines import LINES

# symbol:broker number, each proven by the paper broker on 2026-12-28, priced in dollars
PROVEN = (
    "MSFT:272093 AMZN:3691937 GOOGL:208813719 META:107113386 AVGO:313130367 ANT:943990769"
    " JPM:1520593 LLY:9160 V:49462172 UNH:13272 XOM:895178251 MA:38685693 COST:272997 HD:7930"
    " PG:11054 JNJ:8719 ABBV:118089500 WMT:13824 NFLX:15124833 BAC:10098 CRM:29624264"
    " ORCL:272800 CVX:5684 KO:8894 MRK:70101545 PEP:11017 ADBE:265768 LIN:617155599 TMO:12869"
    " ACN:67889930 MCD:9408 CSCO:268084 ABT:4065 WFC:10375 IBM:8314 GE:498843743 CAT:5437"
    " QCOM:273544 TXN:13096 DIS:6459 INTU:270662 AMAT:266093 VZ:4901"
)


def test_one_command_lists_the_american_shares_wanted_with_their_facts_and_none_is_tradable(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert lines_wanted.main() == 0
    said = [row.split() for row in capsys.readouterr().out.splitlines()]
    rows = {words[1]: words for words in said if words[:1] == ["US"]}
    assert len(rows) <= 50
    for pair in PROVEN.split():
        symbol, number = pair.split(":")
        words = rows[symbol]
        assert {number, "USD", "2026-12-28"} <= set(words), f"{symbol}: {words}"
    tradable = {line.symbol for line in LINES if line.venue == "US"}
    assert not tradable & set(rows)
