"""judge_basket - DEVELOPED SHARES OUTSIDE THE US AS FOUR OLDER LONDON LINES HE COULD HOLD.

XMWX, that kind's own line, began in August 2024, too young to judge. What stands for it is measured
against it on the days both hold and refused, with its figures, outside the tolerance here. THIS IS
THE SECOND TRY: the first, the US fund EFA, missed (days 0.51, months 0.947). The four lines, their
weights and resets, with the same tolerance, were committed (a6b67fd4, 21 December 2026) before they
were measured, once: 554 days, 0.35% a year apart, days 0.98, months 0.999, worst month 0.38%. They
were chosen on fund, first day, dividends and days without a trade, no price being looked at."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from operator import mul
from statistics import median

import numpy as np
from numpy.typing import NDArray

from desk.lines import Line
from desk.store import Bar
from lab.judge_book import FULL
from lab.universe_parts import AGREE, YEARS

#: THE TOLERANCE, written down on 21 December 2026 before any fund was measured by this file.
APART_A_YEAR = 0.01  #: the most the two may differ in a year's return, either way
FIT_A_DAY = 0.60  #: the least their daily moves agree
APART_A_MONTH = 0.03  #: the most their returns may differ in the worst month
#: and their monthly returns agree by at least `AGREE`, over at least `YEARS` years of months

#: A day whose close is the line's price in dollars, though the line is quoted in pounds, as the
#: archive gives seven of XMWX's: off its neighbours' middle by the day's rate, within NEAR.
AROUND, NEAR, STEP = 5, Decimal("0.05"), Decimal("1.06")

#: SMEA's units in the archive, each day set against the issuer's NAV in euros (ishares.com, read
#: 21 December 2026) and the ECB's pound rate: a hundredth of its pounds up to 24 November 2023
#: (0.60075 beside 59.99); euros from the 27th (68.8472, the NAV to the cent) to 24 April 2024 and
#: on 24 October 2025; else pounds (90.29 beside 90.33). Before 5 August 2011 the three are mixed.
SMEA_FROM, HUNDREDTH_TO = date(2011, 8, 5), date(2023, 11, 24)
EUROS = ((date(2023, 11, 27), date(2024, 4, 24)), (date(2025, 10, 24), date(2025, 10, 24)))
EURO_STEP = Decimal("1.13")  #: a euro day stands 1.15 to 1.20 times its neighbours in pounds
ISA_UNCONFIRMED = frozenset({"SJPA", "CCAU"})  #: no issuer's page seen to say so: no ticket yet

#: Each index's market value in millions of dollars in MSCI's factsheets of 30 November 2026
#: (msci.com, documents/10199/255599): Europe, Japan, Canada (12.6% of MSCI World ex USA's
#: 23,553,740.68) and Pacific ex Japan. No line for Israel, 1%. Today's, for every year.
VALUES = tuple(map(Decimal, ("13310152.66", "4919607.95", "2967771.33", "2128835.23")))
WEIGHTS = tuple(int(value * FULL / sum(VALUES)) for value in VALUES)  #: basis points of the basket
RESET = (3, 6, 9, 12)  #: put back to them at these months' first session, as MSCI reviews

Pounds = Sequence[Mapping[date, Decimal]]  #: each line's closes in pounds, a day
Rates = Mapping[date, Decimal]  #: pounds per dollar, a day


class Lacks(ValueError):
    """A line the pound figure needs that is not held, not long enough, or may not stand."""


@dataclass(frozen=True)
class Fit:
    """What stands for a London line measured against it over the days both hold, in pounds."""

    days: int
    a_year: float  #: its yearly return less the line's
    daily: float  #: how their daily moves agree
    monthly: float  #: how their monthly returns agree
    worst: float  #: the widest month between them

    def inside(self) -> bool:
        """Whether every figure is inside the tolerance."""
        near = abs(self.a_year) <= APART_A_YEAR and self.worst <= APART_A_MONTH
        return near and self.daily >= FIT_A_DAY and self.monthly >= AGREE

    def words(self) -> str:
        """The figures beside their tolerance."""
        near = f"{self.a_year:+.2%} a year apart (at most {APART_A_YEAR:.0%}), days agree"
        fits = f"{self.daily:.2f} (at least {FIT_A_DAY}), months {self.monthly:.3f} (at least"
        worst = f"{AGREE}), worst month {self.worst:.2%} apart (at most {APART_A_MONTH:.0%})"
        return f"{self.days} days both hold: {near} {fits} {worst}"


def _off(held: Sequence[Bar]) -> dict[date, Decimal]:
    """Each day's close over the middle of its neighbours'."""
    near = (held[max(0, n - AROUND) : n + AROUND + 1] for n in range(len(held)))
    return {b.day: b.close / median(o.close for o in by) for b, by in zip(held, near, strict=True)}


def dollar_days(line: Line, held: Sequence[Bar], rates: Rates) -> tuple[date, ...]:
    """The days a line quoted in pounds is priced in dollars, by the rule above: to be left out as
    if its market were shut, never turned back by a guess."""
    dear = {day: by for day, by in _off(held).items() if by > STEP and line.currency == "GBP"}
    return tuple(
        day for day, by in dear.items() if day in rates and abs(by * rates[day] - 1) < NEAR
    )


def put_right(line: Line, held: Sequence[Bar]) -> Sequence[Bar]:
    """SMEA's bars in pounds by the record above, a day in euros left out; any other line's as they
    are. The store keeps the raw ones. Every raw close is first proved to stand on its recorded side
    of one pound, and none since to jump as a euro day does: else refused, never turned."""
    if line.symbol != "SMEA":
        return held
    read = [b for b in held if b.day >= SMEA_FROM]
    if moved := [b.day for b in read if (b.close < 1) != (b.day <= HUNDREDTH_TO)]:
        raise Lacks(f"SMEA is no longer in its recorded units, first on {moved[0]}")
    right = [
        Bar(b.day, b.open * by, b.high * by, b.low * by, b.close * by, b.volume)
        for b in read
        if not any(first <= b.day <= last for first, last in EUROS)
        for by in (100 if b.day <= HUNDREDTH_TO else 1,)
    ]
    late = [b for b in right if b.day > EUROS[0][1]]
    if euros := [day for day, by in _off(late).items() if by > EURO_STEP]:
        raise Lacks(f"SMEA may be in euros on {euros[0]}, a day not in its record")
    return right


def in_pounds(line: Line, held: Sequence[Bar], rates: Rates) -> dict[date, Decimal]:
    """A London line's closes in pounds; a dollar line's day with no rate is left out."""
    if line.currency == "GBP":
        return {bar.day: bar.close for bar in held}
    return {bar.day: bar.close * rates[bar.day] for bar in held if bar.day in rates}


def compare(mine: Mapping[date, Decimal], theirs: Mapping[date, Decimal]) -> Fit:
    """One series of closes against another on every day both hold, in one currency; refused on too
    few months to tell."""
    days = sorted(mine.keys() & theirs.keys())
    ends = [a for a, b in zip(days, days[1:], strict=False) if a.month != b.month] + days[-1:]
    if len(ends) <= 12 * YEARS:
        raise Lacks(f"only {len(days)} days both hold, {YEARS} years of months are needed")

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


def _kept(pounds: Pounds, days: Sequence[date]) -> Iterator[tuple[list[Decimal], Decimal]]:
    """Each day's worth of each line held, and of them all: bought at the weights, kept as shares,
    put back at each reset. A line with no close that day keeps its last."""
    if not days or any(min(one, default=date.max) > days[0] for one in pounds):
        raise Lacks("a line of the basket has no price yet on its first day")
    now = [one[max(day for day in one if day <= days[0])] for one in pounds]
    shares, month = [Decimal(0)] * len(now), 0
    for day in days:
        now = [one.get(day, last) for one, last in zip(pounds, now, strict=True)]
        total = sum(map(mul, shares, now), Decimal(0)) or Decimal(100)
        if month == 0 or (day.month in RESET and day.month != month):
            shares = [total * by / sum(WEIGHTS) / one for by, one in zip(WEIGHTS, now, strict=True)]
        month = day.month
        yield [*map(mul, shares, now)], total


def worth(pounds: Pounds) -> dict[date, Decimal]:
    """The basket's worth on each day all its lines traded, before any cost."""
    days = sorted(set.intersection(*(set(one) for one in pounds)))
    return {day: total for day, (_, total) in zip(days, _kept(pounds, days), strict=True)}


def parts(pounds: Pounds, days: Sequence[date]) -> NDArray[np.float64]:
    """Each line's part of the basket at each day's close, so that no line is traded for the
    basket's own sake between two resets."""
    return np.array([[float(one / total) for one in each] for each, total in _kept(pounds, days)])
