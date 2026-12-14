"""longrun - A CENTURY OF MONTH-END US SHARE RETURNS AND CASH RATES from July 1926: French's
monthly table (`Date,Mkt-RF,SMB,HML,RF`: yyyymm, percents). Shares return Mkt-RF + RF; both it and
RF are kept as growth indexes from 100, a flat bar dated the month's LAST day, when its return is
known. Never averaged; a missing, repeated or unreadable month, or -99.99, is refused by date."""

from __future__ import annotations

import csv
from calendar import monthrange
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO
from pathlib import Path

from desk.bars import Source
from desk.lines import Line
from desk.store import Bar
from lab.shiller import number
from lab.universe_history import fill

JULY_1926 = date(1926, 7, 1)
FRENCH_SHARES = Line("USMKT", "US", "USD", 1, underlying="US shares, total return", source="French")
FRENCH_CASH = Line("USCASH", "US", "USD", 1, underlying="US cash return index", source="French")


def _percent(day: date, row: dict[str, str], key: str) -> Decimal:
    """A month's percent, or a refusal naming the month: unreadable, or French's -99.99 for none."""
    try:
        pct = Decimal(row[key])
    except (InvalidOperation, KeyError, TypeError):
        raise ValueError(f"{day} has no readable {key}: {row.get(key)!r}") from None
    if not pct.is_finite() or pct <= -99:
        raise ValueError(f"{day} has {key} {pct}, a missing value or a loss of the whole")
    return pct


def indexes(text: str, start: date = JULY_1926) -> tuple[list[Bar], list[Bar]]:
    """The share and cash growth bars, one a month from `start`, each dated its month's last
    day; a month missing, repeated or unreadable is refused with its date."""
    shares: list[Bar] = []
    cash: list[Bar] = []
    level = [Decimal(100), Decimal(100)]
    for row in csv.DictReader(StringIO(text)):
        month = row.get("Date") or ""
        if len(month) != 6 or not month.isdigit():
            raise ValueError(f"{month!r} is not a yyyymm month")
        first = date(int(month[:4]), int(month[4:]), 1)
        if number(first) != number(shares[-1].day if shares else start) + bool(shares):
            raise ValueError(f"{first} is not the month after the one before it")
        cash_pct = _percent(first, row, "RF")
        for i, pct in enumerate((_percent(first, row, "Mkt-RF") + cash_pct, cash_pct)):
            level[i] = (level[i] * (1 + pct / 100)).quantize(Decimal("0.0001"))
        last = first.replace(day=monthrange(first.year, first.month)[1])
        for out, v in zip((shares, cash), level, strict=True):
            out.append(Bar(last, v, v, v, v, 0))
    if not shares:
        raise ValueError(f"the table does not begin at {start}")
    return shares, cash


def keep(path: Path, text: str) -> int:
    """The table's months kept through the one writer, each month once; how many were new."""
    shares, cash = indexes(text)
    return fill(path, FRENCH_SHARES, Source.FRENCH, shares) + fill(
        path, FRENCH_CASH, Source.FRENCH, cash
    )
