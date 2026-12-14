"""longrun - A CENTURY OF MONTH-END US SHARE RETURNS AND FRENCH_CASH RATES from July 1926: French's
monthly table (`Date,Mkt-RF,SMB,HML,RF`: yyyymm, percents of the month end to end). Shares return
Mkt-RF + RF; both it and the cash rate RF are kept as growth indexes from 100 at June 1926, a flat
bar on each month's first day. Never averaged; a missing or repeated month is refused by date."""

from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
from io import StringIO
from pathlib import Path

from desk.bars import Source
from desk.lines import Line
from desk.store import Bar
from lab.shiller import number
from lab.universe_history import fill

JULY_1926 = date(1926, 7, 1)
FRENCH_SHARES = Line(
    "USMKT", "US", "USD", 1, underlying="US shares total return index", source="French"
)
FRENCH_CASH = Line(
    "USFRENCH_CASH", "US", "USD", 1, underlying="US cash return index", source="French"
)


def indexes(text: str) -> tuple[list[Bar], list[Bar]]:
    """The share and cash growth bars, one a month from July 1926; a month missing, repeated or
    unreadable is refused with its date."""
    shares: list[Bar] = []
    cash: list[Bar] = []
    level = [Decimal(100), Decimal(100)]
    for row in csv.DictReader(StringIO(text)):
        day = date(int(row["Date"][:4]), int(row["Date"][4:]), 1)
        if number(day) != number(shares[-1].day if shares else JULY_1926) + bool(shares):
            raise ValueError(f"{day} is not the month after the one before it")
        cash_pct = Decimal(row["RF"])
        for i, pct in enumerate((Decimal(row["Mkt-RF"]) + cash_pct, cash_pct)):
            level[i] = (level[i] * (1 + pct / 100)).quantize(Decimal("0.0001"))
        shares.append(Bar(day, level[0], level[0], level[0], level[0], 0))
        cash.append(Bar(day, level[1], level[1], level[1], level[1], 0))
    if not shares:
        raise ValueError(f"the table does not begin at {JULY_1926}")
    return shares, cash


def keep(path: Path, text: str) -> int:
    """The table's months kept through the one writer, each month once; how many were new."""
    shares, cash = indexes(text)
    return fill(path, FRENCH_SHARES, Source.FRENCH, shares) + fill(
        path, FRENCH_CASH, Source.FRENCH, cash
    )
