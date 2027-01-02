"""lines_wanted - the American shares wanted on paper and not yet lines (RB-1128, D3-1).

A list to read, never the instrument master: no order path can trade a share for being here.
`python -m desk.lines_wanted` prints each with its broker number, money and proof date.
"""

from __future__ import annotations

import sys
from datetime import date

from desk.lines import CURRENCY

#: The day the paper broker answered for each share below.
PROVEN_ON = date(2026, 12, 28)
#: Each share's ticker and the broker's own number for it, as the paper broker gave it.
US_WANTED = (
    "MSFT:272093 AMZN:3691937 GOOGL:208813719 META:107113386 AVGO:313130367 ANT:943990769"
    " JPM:1520593 LLY:9160 V:49462172 UNH:13272 XOM:895178251 MA:38685693 COST:272997 HD:7930"
    " PG:11054 JNJ:8719 ABBV:118089500 WMT:13824 NFLX:15124833 BAC:10098 CRM:29624264"
    " ORCL:272800 CVX:5684 KO:8894 MRK:70101545 PEP:11017 ADBE:265768 LIN:617155599 TMO:12869"
    " ACN:67889930 MCD:9408 CSCO:268084 ABT:4065 WFC:10375 IBM:8314 GE:498843743 CAT:5437"
    " QCOM:273544 TXN:13096 DIS:6459 INTU:270662 AMAT:266093 VZ:4901"
)


def main() -> int:
    """Print one row a wanted share: market, ticker, broker number, money, proof date."""
    for pair in US_WANTED.split():
        symbol, number = pair.split(":")
        sys.stdout.write(f"US {symbol} {number} {CURRENCY['US']} {PROVEN_ON}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
