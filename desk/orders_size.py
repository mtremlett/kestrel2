"""orders_size - THE ORDER'S SIZING: the holdings the one capital number is cut in, a line's room,
the most whole shares that fit it, the share of the capital risked at the stop, and the liquidity
cap on the pounds a line traded. desk.orders gives them to its callers."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from desk.lines import Line
from desk.store import Bar

if TYPE_CHECKING:
    from desk.orders import Settings

#: His ruling of 13 November 2026 (docs/DECISIONS.md): at most five holdings, each a fifth of
#: the capital counted at what the line controls.
HOLDINGS = 5
#: His 4 Dec ruling (O236): a buy sized from bars rests its stop 2 ATR(14) under the entry and
#: risks this share of the capital (the zoo's one share needs no such share).
RISK = Decimal("0.005")
#: SIZ-10, the one home (R-MONEY, docs/DECISIONS.md): no position above this share of its line's
#: traded value over the last TRADED_DAYS sessions, so the desk never is the market.
LIQUIDITY = Decimal("0.01")
TRADED_DAYS = 20
#: His 22 Dec ruling on five-times funds: at most 2% of the pot in one.
FIVE_TIMES = 5
FIVE_TIMES_SHARE = Decimal("0.02")


@dataclass(frozen=True)
class Sizing:
    """Each limit a buy was sized by; None is a limit that did not apply to it."""

    room: Decimal  #: pounds the holding may cost
    fits: int  #: the most whole shares that room allows
    at_risk: int | None  #: the most the risk limit allows, where the bars were given
    liquid: int | None  #: the most the liquidity limit allows, where the traded pounds were
    held: int  #: shares of the line already held


def most(room: Decimal, one: Decimal, paid: Callable[[int], Decimal]) -> int:
    """The most whole shares whose cost (paid) fits the room, 0 if one does not; one is the
    pounds of a share, which bounds the search."""
    over = int(room / one) + 2
    fits, step = over - 1, over // 500 + 1  #: costs are small, so it is just under the bound
    while fits > 0 and paid(fits) > room:
        over, fits, step = fits, fits - step, 2 * step
    fits = max(fits, 0)
    while over - fits > 1:  #: cost grows with the shares, so halve the gap until it closes
        middle = (fits + over) // 2
        fits, over = (middle, over) if paid(middle) <= room else (fits, middle)
    return fits


def risk_cap(risk: Decimal, settings: Settings, loss: Decimal, fx: Decimal) -> int:
    """The most whole shares that lose `risk` of the capital at `loss` a share (line currency)."""
    return int(risk * settings.capital / (loss * fx))


def room(line: Line, settings: Settings) -> Decimal:
    """Pounds one holding in the line may cost: a fifth of the capital, counted at what the
    line controls; a five-times line's holding costs at most FIVE_TIMES_SHARE of the capital."""
    if line.leverage >= FIVE_TIMES:
        return settings.capital * FIVE_TIMES_SHARE
    return settings.capital / settings.holdings / line.leverage


def traded_value(bars: Sequence[Bar], fx: Decimal) -> Decimal:
    """The pounds a line traded over its last TRADED_DAYS bars, each at its close, at fx."""
    return sum((b.close * b.volume for b in bars[-TRADED_DAYS:]), Decimal(0)) * fx
