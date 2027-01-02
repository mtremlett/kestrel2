"""earnings_history - each company's past quarters of earnings, as a vendor tells them (RB-918):
the quarter's last day, the day it was told, the earnings a share and the forecast. The evening
collection (desk.collector) asks for one company an evening and keeps the answer. A quarter is
known only from the day after it was told: the hour it was told at is not given."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from desk.lines import LINES

PAST_QUARTER = "quarter"  #: the fact's kind: never "earnings", which names announcement days
#: A company is a US line that tracks nothing but itself (the master's `underlying`): no fund.
COMPANIES = tuple(x.symbol for x in LINES if x.venue == "US" and x.underlying == x.symbol)
A_NUMBER = re.compile(r"-?\d+(\.\d+)?")


@dataclass(frozen=True)
class Fact:
    """One thing a vendor said: its kind, what it is about, when (a day or a UTC moment) and
    the value, the headline's words for news. Here, below desk.collector, which imports it."""

    kind: str
    subject: str
    at: str
    value: str


@dataclass(frozen=True)
class Quarter:
    """One company's quarter as told."""

    company: str
    ended: date
    told: date
    earnings: Decimal  #: a share
    forecast: Decimal | None  #: None when the vendor had none: never nought


class Refused(ValueError):
    """An answer not to be kept. Its words are the company's and the quarter's, never a key."""


def asks(key: str, day: date) -> Iterator[tuple[str, str]]:
    """One company a weekday, in turn: the free tier's calls are few. Weekdays are counted,
    not days, or a company whose turn fell on a weekend would never be asked."""
    weekdays = day.toordinal() // 7 * 5 + day.toordinal() % 7
    symbol = COMPANIES[weekdays % len(COMPANIES)]
    address = "https://www.alphavantage.co/query?function=EARNINGS"
    yield symbol, f"{address}&symbol={symbol}&apikey={key}"


def _quarter(symbol: str, row: Any) -> Quarter:
    name = f"{symbol} quarter ending {row['fiscalDateEnding']}"
    earnings, forecast = str(row["reportedEPS"]), str(row["estimatedEPS"])
    if not A_NUMBER.fullmatch(earnings):
        raise Refused(f"{name} refused: no earnings number")
    if forecast != "None" and not A_NUMBER.fullmatch(forecast):
        raise Refused(f"{name} refused: its forecast is no number")
    ended, told = (date.fromisoformat(row[at]) for at in ("fiscalDateEnding", "reportedDate"))
    if told < ended:
        raise Refused(f"{name} refused: told {told}, before it ended")
    expected = None if forecast == "None" else Decimal(forecast)
    return Quarter(symbol, ended, told, Decimal(earnings), expected)


def read(symbol: str, body: bytes) -> tuple[Quarter, ...]:
    """A company's quarters from the vendor's answer, oldest first; all or none."""
    rows = json.loads(body)["quarterlyEarnings"]  # a rate-limit note has none: loud
    if not rows:
        raise Refused(f"{symbol}: the answer holds no past quarter")
    return tuple(sorted((_quarter(symbol, row) for row in rows), key=lambda q: q.ended))


def facts(symbol: str, body: bytes, _day: date) -> Iterator[Fact]:
    """The collector's reader: each quarter as a fact of the day it was told."""
    for q in read(symbol, body):
        yield Fact(PAST_QUARTER, symbol, str(q.told), f"{q.ended} {q.earnings} {q.forecast}")


def known(quarters: Sequence[Quarter], day: date) -> tuple[Quarter, ...]:
    """The quarters known on a day: those told before it."""
    return tuple(q for q in quarters if q.told < day)
