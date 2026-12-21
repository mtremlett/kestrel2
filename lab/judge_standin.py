"""judge_standin - A LONDON LINE'S MISSING YEARS, STOOD IN FOR BY ITS US FUND, OR NOT AT ALL.

A London line begun too lately to be judged may take its kind's US fund for the years before it: the
fund with its dividends in, turned into the line's own currency at each day's rate, on London's
sessions only, joined to the line's first close. First the fund is measured against the line on
the days both hold, and one outside the tolerance here is refused with its figures. A joined line
says how many of its sessions are the fund's."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from statistics import median

import numpy as np
from numpy.typing import NDArray

from desk import venues
from desk.lines import Line
from desk.store import Bar
from lab.universe_parts import AGREE, YEARS

#: THE TOLERANCE, written down on 21 December 2026 before any fund was measured by this file.
APART_A_YEAR = 0.01  #: the most the two may differ in a year's return, either way
FIT_A_DAY = 0.60  #: the least their daily moves agree: New York closes four and a half hours later
APART_A_MONTH = 0.03  #: the most their returns may differ in the worst month
#: and their monthly returns agree by at least `AGREE`, over at least `YEARS` years of months

#: A day whose close is the line's price in dollars, though the line is quoted in pounds, as the
#: archive gives a few of XMWX's (27 August 2024 to 1 April 2026): off its neighbours' middle by
#: the day's rate to within NEAR, and by more than STEP as it stands.
AROUND, NEAR, STEP = 5, Decimal("0.05"), Decimal("1.15")

Rates = Mapping[date, Decimal]  #: pounds per dollar, a day


class Outside(ValueError):
    """A fund that may not stand in for the line, with why."""


@dataclass(frozen=True)
class Fit:
    """A US fund measured against the London line over the days both hold, in one currency."""

    days: int
    a_year: float  #: the fund's yearly return less the line's
    daily: float  #: how their daily moves agree
    monthly: float  #: how their monthly returns agree
    worst: float  #: the widest month between them

    def inside(self) -> bool:
        """Whether every figure is inside the tolerance."""
        return bool(
            abs(self.a_year) <= APART_A_YEAR
            and self.daily >= FIT_A_DAY
            and self.monthly >= AGREE
            and self.worst <= APART_A_MONTH
        )

    def words(self) -> str:
        """The figures beside their tolerance."""
        return (
            f"{self.days} days both hold: {self.a_year:+.2%} a year apart (at most"
            f" {APART_A_YEAR:.0%}), days agree {self.daily:.2f} (at least {FIT_A_DAY}), months"
            f" {self.monthly:.3f} (at least {AGREE}), worst month {self.worst:.2%} apart (at most"
            f" {APART_A_MONTH:.0%})"
        )


def dollar_days(line: Line, held: Sequence[Bar], rates: Rates) -> tuple[date, ...]:
    """The days a line quoted in pounds is priced in dollars, by the rule above: to be left out as
    if its market were shut, never turned back by a guess."""
    if line.currency != "GBP":
        return ()
    found = []
    for n, bar in enumerate(held):
        off = bar.close / median(b.close for b in held[max(0, n - AROUND) : n + AROUND + 1])
        if off > STEP and bar.day in rates and abs(off * rates[bar.day] - 1) < NEAR:
            found.append(bar.day)
    return tuple(found)


def _in_its_money(line: Line, fund: Sequence[Bar], rates: Rates) -> dict[date, Decimal]:
    """The fund's closes in the line's currency on London's sessions, none on a day with no rate."""
    london = set(venues.sessions(line.venue, fund[0].day, fund[-1].day))
    if line.currency == "USD":
        return {bar.day: bar.close for bar in fund if bar.day in london}
    return {b.day: b.close * rates[b.day] for b in fund if b.day in london and b.day in rates}


def in_pounds(line: Line, held: Sequence[Bar], rates: Rates) -> dict[date, Decimal]:
    """A London line's closes in pounds; a dollar line's day with no rate is left out."""
    if line.currency == "GBP":
        return {bar.day: bar.close for bar in held}
    return {bar.day: bar.close * rates[bar.day] for bar in held if bar.day in rates}


def measure(line: Line, held: Sequence[Bar], fund: Sequence[Bar], rates: Rates) -> Fit:
    """The fund against the line, in the line's currency, by `compare`."""
    return compare({bar.day: bar.close for bar in held}, _in_its_money(line, fund, rates))


def compare(mine: Mapping[date, Decimal], theirs: Mapping[date, Decimal]) -> Fit:
    """One series of closes against another on every day both hold, in one currency; refused on too
    few months to tell."""
    days = sorted(mine.keys() & theirs.keys())
    ends = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month] + days[-1:]
    if len(ends) <= 12 * YEARS:
        raise Outside(f"only {len(days)} days both hold, {YEARS} years of months are needed")

    def moves(at: Sequence[date]) -> NDArray[np.float64]:
        prices = np.array([[float(one[day]) for day in at] for one in (theirs, mine)])
        return np.asarray(prices[:, 1:] / prices[:, :-1] - 1, dtype=np.float64)

    months = moves(ends)
    grown = [float(one[days[-1]] / one[days[0]]) for one in (theirs, mine)]
    yearly = [g ** (365.25 / (days[-1] - days[0]).days) - 1 for g in grown]
    return Fit(
        days=len(days),
        a_year=yearly[0] - yearly[1],
        daily=float(np.corrcoef(moves(days))[0, 1]),
        monthly=float(np.corrcoef(months)[0, 1]),
        worst=float(np.abs(months[0] - months[1]).max()),
    )


def joined(
    line: Line, held: Sequence[Bar], fund: Sequence[Bar], rates: Rates
) -> tuple[list[Bar], int]:
    """The line's bars with the fund's before its first, scaled to meet it on the first day both
    hold, and how many are the fund's; refused with the figures when outside the tolerance."""
    if not (fit := measure(line, held, fund, rates)).inside():
        raise Outside(f"its US fund may not stand in for its missing years, {fit.words()}")
    theirs = _in_its_money(line, fund, rates)
    meet = next(bar for bar in held if bar.day in theirs)
    scale = meet.close / theirs[meet.day]
    before = [
        Bar(day, *(close * scale,) * 4, 0)
        for day, close in sorted(theirs.items())
        if day < held[0].day
    ]
    return [*before, *held], len(before)
