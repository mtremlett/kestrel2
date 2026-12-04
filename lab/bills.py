"""bills - THE US SHORT-RATE MONTHLY LINE from January 1901, parsed from a free monthly table
(`Date,Rate,Source`: the first day of a month, the rate in percent a year, and where that month's
rate came from). Treasury bills began in 1929; before then a month's source names the free
historical short rate used in their place, so every month says what it is. Pure: text in, months
out; the fetch and the store's one writer belong to the caller. A missing or repeated month, or a
rate that cannot be, is refused with its date."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO

from desk.lines import Line
from lab.shiller import JANUARY_1901

MOST_PERCENT = Decimal(100)
#: A reference series, never traded: each month's rate (percent a year) is the close of a bar.
RATE_LINE = Line(
    "USBILL", "US", "USD", 1, underlying="US short rate, percent a year", source="Bills"
)


@dataclass(frozen=True)
class Month:
    """One month's short rate, in percent a year, and the source that gave it."""

    day: date
    rate: Decimal
    source: str


def monthly(text: str) -> list[Month]:
    """The table's months from January 1901 on, one a month, each naming its source."""
    months: list[Month] = []
    for row in csv.DictReader(StringIO(text)):
        day = date.fromisoformat(row["Date"])
        if day < JANUARY_1901:
            continue
        if day.day != 1 or (months and _number(day) != _number(months[-1].day) + 1):
            raise ValueError(f"{day} is not the month after the one before it")
        months.append(Month(day, _rate(day, row.get("Rate")), _source(day, row.get("Source"))))
    if not months or months[0].day != JANUARY_1901:
        raise ValueError(f"the table does not begin at {JANUARY_1901}")
    return months


def _rate(day: date, cell: str | None) -> Decimal:
    """A finite rate from 0 to 100 percent, or a refusal naming the month."""
    try:
        rate = Decimal(cell or "")
    except InvalidOperation:
        raise ValueError(f"{day} has a rate that is not a number: {cell!r}") from None
    if not rate.is_finite() or not 0 <= rate <= MOST_PERCENT:
        raise ValueError(f"{day} has a rate outside 0 to {MOST_PERCENT} percent: {rate}")
    return rate


def _source(day: date, cell: str | None) -> str:
    """The month's named source, or a refusal naming the month."""
    source = (cell or "").strip()
    if not source:
        raise ValueError(f"{day} names no source")
    return source


def _number(day: date) -> int:
    """The month's count since year 0, so the next month is one more."""
    return day.year * 12 + day.month
