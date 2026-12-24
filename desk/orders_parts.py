"""orders_parts - THE BROKER'S FEE SCHEDULE AND THE COST ASSUMPTIONS, the lower part of
desk.orders: the numbers that price a leg. desk.orders gives them to its callers."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class _Fee:
    """A venue's commission for lines quoted in one currency, in that currency: per share plus
    a share of the value, no less than a minimum, and no more than a share of the value (cap)
    or an amount (most) where there is one. A sale's own cost, its regulators' fees: a share
    of the value, and an amount for each share sold up to the most one sale pays. And the
    venue's exchange and clearing fees, which IBKR defines in POUNDS for every London line
    whatever its quote: a share of the value, at least market_least, and clearing a trade."""

    per_share: Decimal
    of_value: Decimal
    minimum: Decimal
    cap: Decimal | None
    sold_value: Decimal
    sold_share: Decimal
    sold_most: Decimal
    most: Decimal | None = None
    market: Decimal = Decimal(0)
    market_least: Decimal = Decimal(0)
    clearing: Decimal = Decimal(0)


#: Interactive Brokers UK, IBKR Pro TIERED (his switch, from Fri 4 Dec 2026), read from its
#: published schedule (interactivebrokers.co.uk, stocks, Europe and the LSE's fee page) on
#: 5 December 2026, at the first tier (under 40 million pounds a month): a London line quoted
#: in pounds pays 0.05% of the value, at least 1 pound; one quoted in dollars 0.05%, at least
#: 1.70 and at most 39 dollars. Each London trade adds the LSE's exchange fee, 0.0045% of the
#: value, at least 0.11 pounds (its 'All Other'; ETFs 0.10), and 0.06 pounds clearing.
#: The US row keeps the FIXED figures (half a cent a share, at least a dollar, at most 1%), above
#: Tiered's 0.35 cents and 0.02 clearing a share, until the US exchange fees are read (DECISIONS).
#: Dollars are bought by its automatic conversion: 0.03% on the rate, no commission. With
#: every US sale it passes on the regulators' two fees: the SEC's 20.60 dollars a million sold
#: (since 4 April 2026) and FINRA's 0.0195 cents a share, at most 9.79 dollars (its 2026 rate).
BROKER = "Interactive Brokers UK, IBKR Pro Tiered (schedule read 5 December 2026)"
_LSE = (Decimal(0), Decimal("0.0005"))
_VENUE = {
    "market": Decimal("0.000045"),
    "market_least": Decimal("0.11"),
    "clearing": Decimal("0.06"),
}
FEES = {
    ("LSE", "GBP"): _Fee(*_LSE, Decimal(1), None, *(Decimal(0),) * 3, **_VENUE),
    ("LSE", "USD"): _Fee(*_LSE, Decimal("1.70"), None, *(Decimal(0),) * 3, Decimal(39), **_VENUE),
    ("US", "USD"): _Fee(
        Decimal("0.005"),
        Decimal(0),
        Decimal(1),
        Decimal("0.01"),
        Decimal("0.0000206"),
        Decimal("0.000195"),
        Decimal("9.79"),
    ),
}
CONVERSION = Decimal("0.0003")
#: ONE COST TABLE BY TYPE OF LINE, read by the order model and the judge (M4; `orders.assumed`).
#: A leveraged line, a UK share and a line of WIDE, set above the paper ledger's measured cost
#: (docs/DECISIONS.md, 5 Dec): each leg loses 0.11% of its value to half the spread
#: and as much again to slippage, both times the line's leverage, since a line that moves
#: that many times its market is quoted that much wider. A stop sells into a falling
#: market, so its sale slips STOP_SLIPS times as far.
HALF_SPREAD = SLIPPAGE = Decimal("0.0011")
STOP_SLIPS = 3
#: A plain London fund, a US share or fund (docs/DECISIONS.md, 24 Dec): half the spread, and as much
#: again to slippage, so that with the broker's fees a pound line's leg costs 0.20%.
PLAIN = Decimal("0.0007")
#: Plain lines whose own spread was read wider than PLAIN (MSTR: 0.1063%, the middle of thirteen
#: weeks from 2021 to 2026): never charged under what the desk may pay.
WIDE = frozenset({"MSTR"})
#: Each line's half spread as IBKR quoted it (his Sat 12 Dec, docs/DECISIONS.md "an intraday trade
#: pays its line's own quoted spread"): the dearer of the widest week and the first half hours of
#: thirteen weeks from 2021 to 2026, read 12 Dec 2026. Charged by `orders.charges(quoted=True)`.
QUOTED = {
    "AAPL": Decimal("0.000112"),
    "MSFT": Decimal("0.000207"),
    "TSLA": Decimal("0.000358"),
    "MU": Decimal("0.000359"),
    "NVDA": Decimal("0.000402"),
    "AMD": Decimal("0.000449"),
    "ISF": Decimal("0.000484"),
}
