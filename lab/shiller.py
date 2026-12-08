"""shiller - THE S&P 500 TOTAL-RETURN MONTHLY LINE from January 1901, built from Shiller's free
monthly table (the open CSV of his data: date, index price, dividend per year). IBKR has no bars
that old, so the archive is the only source and every bar says so (source `shiller`). The
index starts at January 1901's price; each month it grows by the price change plus a twelfth of
the year's dividend, reinvested. A month is a flat bar (open = high = low = close, no volume),
named by its first day in UTC. Shiller's prices are each month's AVERAGE close; the month-end
line (`month_end`, Welch and Goyal's free monthly table: yyyymm, Index the month's LAST close, D12
the year's dividends) is the same total return on the close a month-end rule judges (Faber), each
bar likewise named by its month's first day though it holds that month's last close; and its
price line (`month_end_price`, the Index alone, no dividend), the level Faber's signal reads.
Pure: text in, bars out; the file's fetch and its place in the store belong to the writer."""

from __future__ import annotations

import csv
from datetime import UTC, date, datetime
from decimal import Decimal
from io import StringIO

from desk.lines import Line
from desk.rollup import Candle

FROM_SHILLER = "shiller"
FROM_WELCH_GOYAL = "welch_goyal"
JANUARY_1901 = date(1901, 1, 1)
#: A reference series, never traded: its months sit as daily-span bars on their first day.
LINE = Line("SPXTR", "US", "USD", 1, underlying="S&P 500 total return", source="Shiller")
#: The same total return on each month's last close (Welch-Goyal), never Shiller's averages.
MONTH_END_LINE = Line(
    "SPXTRM", "US", "USD", 1, underlying="S&P 500 total return, month-end", source="Welch-Goyal"
)
#: The month-end level alone, no dividend: the price a month-end rule's signal reads (Faber).
MONTH_END_PRICE_LINE = Line(
    "SPXM", "US", "USD", 1, underlying="S&P 500 index, month-end", source="Welch-Goyal"
)
_TENTHOUSANDTH = Decimal("0.0001")  #: the store keeps every price to a ten-thousandth


def total_return(text: str) -> list[Candle]:
    """The monthly total-return bars of Shiller's table from January 1901 on, one a month;
    a missing or repeated month, or a price or dividend that cannot be, is refused with its date."""
    rows = csv.DictReader(StringIO(text))
    return _compounded(
        [(date.fromisoformat(r["Date"]), r["SP500"], r["Dividend"]) for r in rows], FROM_SHILLER
    )


def month_end(text: str) -> list[Candle]:
    """The monthly total-return bars of Welch and Goyal's table (yyyymm, Index, D12) from January
    1901 on, each its month's last close; refused as `total_return`'s are."""
    rows = csv.DictReader(StringIO(text))
    return _compounded(
        [(_month(r["yyyymm"]), r["Index"], r["D12"]) for r in rows], FROM_WELCH_GOYAL
    )


def month_end_price(text: str) -> list[Candle]:
    """The same table's month-end Index alone, no dividend, from January 1901 on; refused as
    `month_end`'s are."""
    rows = csv.DictReader(StringIO(text))
    return _compounded([(_month(r["yyyymm"]), r["Index"], "0") for r in rows], FROM_WELCH_GOYAL)


def _month(cell: str) -> date:
    """A yyyymm cell's month, named by its first day; a month that cannot be is refused."""
    return date(int(cell[:4]), int(cell[4:]), 1)


def _compounded(rows: list[tuple[date, str, str]], source: str) -> list[Candle]:
    """Each month's price plus a twelfth of its year's dividend, reinvested, from January 1901."""
    bars: list[Candle] = []
    last: tuple[Decimal, Decimal] | None = None  # the index and the price of the month before
    for month, price_text, dividend_text in rows:
        if month < JANUARY_1901:
            continue
        if month.day != 1 or (bars and (month.year * 12 + month.month) != _number(bars[-1]) + 1):
            raise ValueError(f"{month} is not the month after the one before it")
        price, dividend = Decimal(price_text), Decimal(dividend_text)
        if price <= 0 or dividend < 0:
            raise ValueError(f"{month} has a price or dividend that cannot be")
        index = price if last is None else last[0] * (price + dividend / 12) / last[1]
        last = (index, price)
        close = index.quantize(_TENTHOUSANDTH)
        start = datetime(month.year, month.month, 1, tzinfo=UTC)
        bars.append(Candle(start, close, close, close, close, 0, source))
    if not bars or bars[0].start.date() != JANUARY_1901:
        raise ValueError(f"the table does not begin at {JANUARY_1901}")
    return bars


def _number(bar: Candle) -> int:
    """The month's count since year 0, so the next month is one more."""
    return bar.start.year * 12 + bar.start.month
