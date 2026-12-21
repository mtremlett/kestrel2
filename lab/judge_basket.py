"""judge_basket - DEVELOPED SHARES OUTSIDE THE US AS FOUR OLDER LONDON LINES HE COULD HOLD.

THE SECOND TRY, WRITTEN AS SUCH. The first, the US fund EFA standing in for XMWX, missed its
tolerance (daily moves 0.51 against 0.60, months 0.947 against 0.95) and that tolerance stands.
These lines, their weights, their resets and the same four tolerances (`judge_standin`) were
committed on 21 December 2026 before the basket was measured against XMWX. If it misses, there is
no third try. The lines were chosen on their fund, first day, dividends and days without a trade
alone, no price of theirs being compared with XMWX's."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from desk.lines import Line
from desk.store import Bar
from lab import judge_standin
from lab.judge_book import FULL

#: The London lines, each a fund that keeps its dividends in: iShares Core MSCI Europe (the UK in
#: it), iShares Core MSCI Japan IMI, iShares MSCI Canada (its dollar line: the pound one, CSCA, has
#: 122 days without a trade since 2022, this one 1) and iShares Core MSCI Pacific ex-Japan.
LINES = (
    Line("SMEA", "LSE", "GBP", 1),
    Line("SJPA", "LSE", "GBP", 1),
    Line("CCAU", "LSE", "USD", 1),
    Line("CPJ1", "LSE", "GBP", 1),
)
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


def worth(held: Sequence[Sequence[Bar]], rates: judge_standin.Rates) -> dict[date, Decimal]:
    """The basket's worth in pounds on each day all its lines traded, before any cost."""
    pounds: list[Mapping[date, Decimal]] = [
        judge_standin.in_pounds(line, bars, rates) for line, bars in zip(LINES, held, strict=True)
    ]
    days = sorted(set.intersection(*(set(one) for one in pounds)))
    out: dict[date, Decimal] = {}
    shares: list[Decimal] = []
    for n, day in enumerate(days):
        now = [one[day] for one in pounds]
        total = sum(map(Decimal.__mul__, shares, now), Decimal(0)) if shares else Decimal(100)
        if not shares or (day.month in RESET and day.month != days[n - 1].month):
            shares = [
                total * by / sum(WEIGHTS) / price for by, price in zip(WEIGHTS, now, strict=True)
            ]
        out[day] = total
    return out
