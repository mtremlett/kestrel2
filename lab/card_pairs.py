"""card_pairs - DAILY RULES THAT READ A SECOND FUND BESIDE THE ONE THEY TRADE.

A rule is given the bars of its line and the second fund's closes by date, and says after each close
whether to be in the market from the next open: filled there, it can count from the price paid. A
row names it with its settings and the card's own test, and is refused if a case comes out other."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from desk.store import Bar

FIRST, HALF, ZERO = date(2020, 1, 1), Decimal("0.5"), Decimal(0)


@dataclass(frozen=True)
class GrowingLead:
    """g673: in on the line's `n`-day gain less the second fund's, `lead` per cent or more and over
    its own `mean`-day mean, the house RSI under `under`, from bar `first` on; out on a close
    `trail` per cent under the highest of the price paid and the closes since, a lead under nought,
    an RSI over `over`, or the `days`-th day after the signal."""

    n: int
    lead: Decimal
    mean: int
    rsi: int
    under: int
    over: int
    trail: int
    days: int
    first: int

    @property
    def warm(self) -> int:
        """The bars it reads before it may first decide."""
        return self.first - 1

    def wants(self, bars: Sequence[Bar], other: Mapping[date, Decimal]) -> dict[date, bool]:
        """Whether to be in the market from the open after each bar."""
        said, held, peak = dict[date, bool](), 0, ZERO
        leads, rsis = self._leads(bars, other), self._rsis([bar.close for bar in bars])
        for at, (bar, rsi) in enumerate(zip(bars, rsis, strict=True), 1):
            lead, mean = leads.get(bar.day, (ZERO, ZERO))  #: no lead known: no buy, no sale on it
            if held:
                peak = max(bar.open if held == 1 else peak, bar.close)
                fell = 100 * bar.close <= (100 - self.trail) * peak
                stays = not (fell or lead < 0 or rsi > self.over or held == self.days)
            else:
                stays = self.lead <= lead > mean and rsi < self.under and at >= self.first
            said[bar.day], held = stays, held + 1 if stays else 0
        return said

    def _leads(
        self, bars: Sequence[Bar], other: Mapping[date, Decimal]
    ) -> dict[date, tuple[Decimal, Decimal]]:
        """The lead in per cent and its mean, today in, on the days both funds have a close; its
        mean is itself, which it is not over, until there are leads enough."""
        both = [(bar.day, bar.close, other[bar.day]) for bar in bars if bar.day in other]
        leads, last = dict[date, tuple[Decimal, Decimal]](), list[Decimal]()
        for (_, was, it), (day, now, its) in zip(both, both[self.n :], strict=False):
            last = [*last, 100 * (now / was - its / it)][-self.mean :]
            mean = sum(last, ZERO) / self.mean if len(last) == self.mean else last[-1]
            leads[day] = last[-1], mean
        return leads

    def _rsis(self, closes: Sequence[Decimal]) -> list[Decimal]:
        """The house RSI: both averages start at the first change; 50 until a day has fallen."""
        up, down, said = ZERO, ZERO, [Decimal(50)]
        for at, (was, now) in enumerate(zip(closes, closes[1:], strict=False)):
            n = self.rsi if at else 1
            up += (max(now - was, ZERO) - up) / n
            down += (max(was - now, ZERO) - down) / n
            said.append(100 * up / (up + down) if down else Decimal(50))
        return said


PAIR_RULES = {"growing_lead": GrowingLead}


def parse(raw: Mapping[str, Any]) -> GrowingLead:
    """The rule a row names, its cases passed, or an error saying what is wrong with it."""
    whole = {name: value for name, value in raw["params"].items() if name != "lead"}
    if wrong := {name for name, value in whole.items() if type(value) is not int or value < 1}:
        raise ValueError(f"params: {sorted(wrong)} are no whole numbers over nought")
    rule = PAIR_RULES[raw["rule"]](lead=Decimal(raw["params"]["lead"]), **whole)
    for n, case in enumerate(raw["cases"]):
        bars, against = _made(case["closes"]), _made(case["against"])
        said = rule.wants(bars, {b.day: a.close for b, a in zip(bars, against, strict=True)})
        held = [at for at, wish in enumerate(said.values(), 1) if wish]
        if held != [at for low, high in case["held"] for at in range(low, high + 1)]:
            raise ValueError(f"case {n} is in after days {held}, not {case['held']}")
    return rule


def _made(prices: Sequence[Any]) -> list[Bar]:
    """A case's made-up bars, from closes each a number or `{ times, of }`, some of them so many
    times over: each bar opened at the close before, half a point beyond the two."""
    parts = [p["of"] * p["times"] if isinstance(p, Mapping) else [p] for p in prices]
    closes = [Decimal(str(price)) for part in parts for price in part]
    return [
        Bar(FIRST + timedelta(n), was, max(was, now) + HALF, min(was, now) - HALF, now, 1000)
        for n, (was, now) in enumerate(zip([closes[0], *closes], closes, strict=False))
    ]
