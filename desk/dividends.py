"""dividends - each company's past dividends, as a vendor tells them (RB-918): the ex-dividend
day, the declaration day when told and the amount a share. The evening collection
(desk.collector) asks for one company an evening and keeps the answer. A dividend is known only
from the day after it was declared; with no declaration day, the day after it went ex."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from desk import earnings_history
from desk.earnings_history import A_NUMBER, Fact, Refused

PAST_DIVIDEND = "dividend"  #: the fact's kind


@dataclass(frozen=True)
class Dividend:
    """One company's dividend as told."""

    company: str
    ex_day: date
    declared: date | None  #: None when the vendor had none: never the ex-dividend day
    amount: Decimal  #: a share


def asks(key: str, day: date) -> Iterator[tuple[str, str]]:
    """The company whose turn it is for its past earnings, asked its past dividends."""
    for symbol, _ in earnings_history.asks(key, day):
        address = "https://www.alphavantage.co/query?function=DIVIDENDS"
        yield symbol, f"{address}&symbol={symbol}&apikey={key}"


def _dividend(symbol: str, row: Any) -> Dividend:
    name = f"{symbol} dividend going ex {row['ex_dividend_date']}"
    ex_day = date.fromisoformat(row["ex_dividend_date"])
    told, amount = str(row["declaration_date"]), str(row["amount"])
    declared = None if told == "None" else date.fromisoformat(told)
    if declared and declared > ex_day:
        raise Refused(f"{name} refused: declared {declared}, after it went ex")
    if not A_NUMBER.fullmatch(amount) or Decimal(amount) <= 0:
        raise Refused(f"{name} refused: its amount is no payment")
    return Dividend(symbol, ex_day, declared, Decimal(amount))


def read(symbol: str, body: bytes) -> tuple[Dividend, ...]:
    """A company's dividends from the vendor's answer, oldest first; all or none. An empty list
    is a company that has paid none."""
    rows = json.loads(body)["data"]  # a rate-limit note has none: loud
    return tuple(sorted((_dividend(symbol, row) for row in rows), key=lambda d: d.ex_day))


def facts(symbol: str, body: bytes, _day: date) -> Iterator[Fact]:
    """The collector's reader: each dividend as a fact of its ex-dividend day."""
    for d in read(symbol, body):
        yield Fact(PAST_DIVIDEND, symbol, str(d.ex_day), f"{d.declared} {d.amount}")


def known(dividends: Sequence[Dividend], day: date) -> tuple[Dividend, ...]:
    """The dividends known on a day: those declared, or else gone ex, before it."""
    return tuple(d for d in dividends if (d.declared or d.ex_day) < day)
