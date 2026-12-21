"""judge_basket - DEVELOPED SHARES OUTSIDE THE US AS FOUR OLDER LONDON LINES HE COULD HOLD.

THE SECOND TRY, WRITTEN AS SUCH. The first, the US fund EFA standing in for XMWX, missed its
tolerance (daily moves 0.51 against 0.60, months 0.947 against 0.95) and that tolerance stands.
These lines, their weights, their resets and the same four tolerances (`judge_standin`) were
committed on 21 December 2026 before the basket was measured against XMWX. It was measured
once: 554 days both hold, 0.35% a year apart, days 0.98, months 0.999, worst month 0.38%. The lines were chosen on their fund, first day, dividends and days without a trade
alone, no price of theirs being compared with XMWX's."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from decimal import Decimal
from operator import mul

import numpy as np
from numpy.typing import NDArray

from lab import universe
from lab.judge_book import FULL

#: The London lines, each a fund that keeps its dividends in: iShares Core MSCI Europe (the UK in
#: it), iShares Core MSCI Japan IMI, iShares MSCI Canada (its dollar line: the pound one, CSCA, has
#: 122 days without a trade since 2022, this one 1) and iShares Core MSCI Pacific ex-Japan.
LINES = universe.BASKET
#: Each index's market value in millions of dollars in MSCI's factsheets of 30 November 2026
#: (msci.com, documents/10199/255599): Europe, Japan, Canada (the 12.6% that MSCI World ex USA's
#: 23,553,740.68 gives it) and Pacific ex Japan. Israel, the last 1%, has no line and is left out.
#: One set of weights for every year: today's, not those of the years before.
VALUES = (
    Decimal("13310152.66"),
    Decimal("4919607.95"),
    Decimal("23553740.68") * Decimal("0.126"),
    Decimal("2128835.23"),
)
WEIGHTS = tuple(int(value * FULL / sum(VALUES)) for value in VALUES)  #: basis points of the basket
RESET = (3, 6, 9, 12)  #: put back to the weights at the first session of these months, as MSCI
#: reviews its indexes each quarter; between two resets each line keeps the shares it had


Pounds = Sequence[Mapping[date, Decimal]]  #: each line's closes in pounds, a day


def _kept(pounds: Pounds, days: Sequence[date]) -> Iterator[tuple[list[Decimal], Decimal]]:
    """Each day's worth of each line held, and of them all: bought at the weights, kept as shares,
    put back at each reset. A line with no close that day keeps its last."""
    now = [next(one[day] for day in days if day in one) for one in pounds]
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
