"""balanced - THE PLAIN FOUR-ASSET HOLDING'S EQUAL-RISK SHARES (RB-1007, his yes of 27 Dec).
Each line weighs one over its yearly swing over the last 252 trading days, read only from the
closes up to the last month end; whole shares are then scaled so their risk at the stops, added
to the risk the book already holds, stays inside the desk's open-risk cap. Data in, data out."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from desk.risk import TRADING_DAYS_A_YEAR, shares_for_risk, volatility

Closes = Sequence[tuple[date, Decimal]]


@dataclass(frozen=True)
class Sized:
    """Whole shares per line, or the lines with too few closes (and then nothing is sized)."""

    shares: Mapping[str, int] = field(default_factory=dict)
    short: tuple[str, ...] = ()


def _month_end(on: date) -> date:
    return on.replace(day=1) - timedelta(days=1)


def _swing(name: str, closes: Closes, upto: date) -> Decimal:
    """The line's yearly swing over its last 252 daily returns up to the month end."""
    seen = [p for d, p in closes if d <= upto][-TRADING_DAYS_A_YEAR - 1 :]
    returns = tuple(float(b / a - 1) for a, b in zip(seen, seen[1:], strict=False))
    swing = volatility(returns) * Decimal(TRADING_DAYS_A_YEAR).sqrt()
    if swing <= 0:
        raise ValueError(f"{name}: its closes up to {upto} never move, its swing cannot weigh it")
    return swing


def equal_risk_shares(
    closes: Mapping[str, Closes],
    stops: Mapping[str, Decimal],
    held: Mapping[str, Decimal],
    capital: Decimal,
    cap: Decimal,
    on: date,
) -> Sized:
    """The whole shares of each line, priced at its month-end close: pounds in proportion to one
    over its swing, scaled so shares x (price - stop) plus the held pounds at risk use the room
    under cap x capital, never past it. A line with under 253 closes to the month end is named
    and nothing at all is sized. A stop at or over its price raises, naming the line."""
    upto = _month_end(on)
    seen = {s: [p for d, p in c if d <= upto] for s, c in closes.items()}
    if short := tuple(sorted(s for s, c in seen.items() if len(c) <= TRADING_DAYS_A_YEAR)):
        return Sized(short=short)
    price = {s: c[-1] for s, c in seen.items()}
    if over := sorted(s for s in seen if stops[s] >= price[s]):
        raise ValueError(f"{', '.join(over)}: a stop at or over its month-end close")
    swing = {s: _swing(s, c, upto) for s, c in closes.items()}
    room = max(capital * cap - sum(held.values(), Decimal(0)), Decimal(0))
    if room == 0:
        return Sized({s: 0 for s in swing})
    risk_a_weight = sum((price[s] - stops[s]) / (price[s] * v) for s, v in swing.items())
    scale = room / risk_a_weight
    return Sized({s: shares_for_risk(scale, price[s], v) for s, v in swing.items()})
