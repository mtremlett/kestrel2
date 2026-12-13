"""leveraged - A LEVERAGED FUND'S DAILY HISTORY made from its index fund's closes, so a test of one
can meet 2000 and 2008 though the real funds start in 2010. Each day the fund takes its multiple of
the index fund's move, less its yearly fee and the cost of borrowing (the multiple less one, at the
US short rate of the month before the earlier close's own, known once it ends, `lab/bills.py`, plus
a spread), for the days between the closes.
It is named as modelled and is never a line the desk can buy. The gate: over the days a modelled
fund and the real one both have, the two grow within one point a year, or the model is refused. A
day reads no later close. Pure: closes in, closes out; fetch and store belong to the caller."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import NamedTuple

from lab.bills import MOST_PERCENT, Month

Closes = Sequence[tuple[date, Decimal]]


class Day(NamedTuple):
    """One day's open, high, low and close."""

    day: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal


YEAR_DAYS = Decimal(365)
ONE_POINT = Decimal("0.01")


@dataclass(frozen=True)
class Modelled:
    """A fund made from an index fund: never a line the desk can buy."""

    name: str
    multiple: int
    closes: tuple[tuple[date, Decimal], ...]
    days: tuple[Day, ...]


def model(
    index: Sequence[Day], bills: Sequence[Month], multiple: int, fee: Decimal, spread: Decimal
) -> Modelled:
    """The index fund's days carried to a fund of `multiple` times its daily move; `fee` and
    `spread` are a year's fraction (0.0095 is 0.95%); the fund starts at the index's first day.
    Its open, high and low are each its own move from the close before, times the multiple, less
    that day's cost; the closes do not move."""
    _ordered([(d.day, d.close) for d in index], "the index fund")
    rates = {(m.day.year, m.day.month): m.rate / MOST_PERCENT for m in bills}
    first = index[0]
    days = [first]
    for before, today in zip(index, index[1:], strict=False):
        rate = rates.get(_month_before(before.day))
        if rate is None:
            raise ValueError(f"no short rate for the month before {before.day}")
        yearly = fee + (multiple - 1) * (rate + spread)
        cost = yearly * Decimal((today.day - before.day).days) / YEAR_DAYS
        held = days[-1].close
        made = [held * (1 + multiple * (p / before.close - 1) - cost) for p in today[1:]]
        if min(made) <= 0:
            raise ValueError(
                f"{multiple}x modelled is wiped out on {today.day}: it would reach {min(made)}"
            )
        days.append(Day(today.day, *made))
    return Modelled(
        f"{multiple}x modelled", multiple, tuple((d.day, d.close) for d in days), tuple(days)
    )


def checked(fund: Modelled, real: Closes) -> Modelled:
    """The fund itself when it grows within one point a year of the real one over the days both
    have, else a refusal naming both figures."""
    _ordered(real, "the real fund")
    both = {d: c for d, c in fund.closes}.keys() & {d for d, _ in real}
    if len(both) < 2:
        raise ValueError(f"{fund.name} and the real fund share fewer than two days")
    mine, theirs = (_yearly([(d, c) for d, c in s if d in both]) for s in (fund.closes, real))
    if abs(mine - theirs) > ONE_POINT:
        raise ValueError(f"{fund.name} grows {mine:.1%} a year, the real fund {theirs:.1%}")
    return fund


def _month_before(day: date) -> tuple[int, int]:
    """The year and month before the month of `day`."""
    return (day.year - 1, 12) if day.month == 1 else (day.year, day.month - 1)


def _yearly(closes: Closes) -> Decimal:
    """The yearly growth of a run of closes from its first day to its last."""
    days = (closes[-1][0] - closes[0][0]).days
    return (closes[-1][1] / closes[0][1]) ** (YEAR_DAYS / days) - 1


def _ordered(closes: Closes, what: str) -> None:
    """Refuse closes that are not on rising days or not above nothing."""
    if len(closes) < 2:
        raise ValueError(f"{what} has fewer than two closes")
    for (before, _), (day, _) in zip(closes, closes[1:], strict=False):
        if day <= before:
            raise ValueError(f"{what}: {day} does not follow {before}")
    for day, close in closes:
        if not close > 0:
            raise ValueError(f"{what}: {day} closes at {close}")
