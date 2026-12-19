"""The Supertrend rule for the leveraged lines, written as two plain holdings (root-blocker 201,
first step: the rule alone, no book and no broker; second step: each holding's own pretend
account, in pounds). Each bar's answer is made from that bar and
the bars before it, so no later bar can change it."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from decimal import Decimal, localcontext
from pathlib import Path

from desk import bars as store
from desk.lines import STUDIED, Line
from desk.orders import Leg, charges
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import shadow

EARLIEST = datetime(2000, 1, 1, tzinfo=UTC)
ST_WINDOW, ST_MULT = 10, Decimal(3)
EMA_WINDOW, CHANDELIER_WINDOW, CHANDELIER_MULT = 200, 22, Decimal(3)


@dataclass(frozen=True)
class Held:
    """Whether each holding is in after each bar: the Supertrend-up flip filtered by the
    200-bar average and left by a chandelier, and the plain flip."""

    filtered: tuple[bool, ...]
    plain: tuple[bool, ...]


def _ranges(bars: Sequence[Bar]) -> list[Decimal]:
    out = [bars[0].high - bars[0].low] if bars else []
    for before, bar in zip(bars, bars[1:], strict=False):
        out.append(
            max(bar.high - bar.low, abs(bar.high - before.close), abs(bar.low - before.close))
        )
    return out


def _wilder(spread: Sequence[Decimal], window: int) -> list[Decimal | None]:
    """Wilder's average true range: none until `window` bars, then smoothed bar by bar."""
    out: list[Decimal | None] = [None] * len(spread)
    if len(spread) < window:
        return out
    last = sum(spread[:window], Decimal(0)) / window
    out[window - 1] = last
    for n in range(window, len(spread)):
        last = (last * (window - 1) + spread[n]) / window
        out[n] = last
    return out


def _flips(bars: Sequence[Bar], width: Sequence[Decimal | None]) -> list[bool]:
    """Supertrend (10, 3): up on a close over the carried upper band, down under the lower."""
    up, upper, lower, out = False, Decimal(0), Decimal(0), []
    for n, bar in enumerate(bars):
        spread = width[n]
        if spread is None:
            out.append(False)
            continue
        mid = (bar.high + bar.low) / 2
        top, floor = mid + ST_MULT * spread, mid - ST_MULT * spread
        if width[n - 1] is not None:
            before = bars[n - 1].close
            top = top if top < upper or before > upper else upper
            floor = floor if floor > lower or before < lower else lower
            up = bar.close > upper or (up and bar.close >= lower)
        upper, lower = top, floor
        out.append(up)
    return out


def held(bars: Sequence[Bar]) -> Held:
    """The two holdings after each hour bar (prices in pence), out until their averages are full."""
    flips = _flips(bars, _wilder(_ranges(bars), ST_WINDOW))
    chandelier = _wilder(_ranges(bars), CHANDELIER_WINDOW)
    alpha, inside, highest = Decimal(2) / (EMA_WINDOW + 1), False, Decimal(0)
    average = bars[0].close if bars else Decimal(0)
    filtered: list[bool] = []
    for n, bar in enumerate(bars):
        average += alpha * (bar.close - average)
        width = chandelier[n]
        if inside and width is not None:
            highest = max(highest, bar.high)
            inside = bar.close >= highest - CHANDELIER_MULT * width
        elif not inside and flips[n] and n >= EMA_WINDOW - 1 and bar.close > average:
            inside, highest = True, bar.high
        filtered.append(inside)
    return Held(tuple(filtered), tuple(flips))


def _account(name: str, line: Line, bars: Sequence[Bar], inside: Sequence[bool]) -> shadow.Row:
    """One holding's £5,000: bought and sold at the open after the bar that turned it in or out."""
    one, cash, shares, trades = Decimal(1), shadow.ACCOUNT, 0, 0
    equity: list[tuple[date, Decimal]] = []
    for n, bar in enumerate(bars):
        if n and inside[n - 1] and not shares:
            shares = shadow._shares(line, bar.open, one, cash)
            cash -= shadow._paid(line, shares, bar.open, one) if shares else 0
            trades += bool(shares)
        elif n and not inside[n - 1] and shares:
            cash += shares * bar.open - charges(line, Leg.SALE, shares, bar.open, one).total
            shares = 0
        sale = charges(line, Leg.SALE, shares, bar.close, one).total if shares else 0
        equity.append((bar.day, cash + shares * bar.close - sale))
    return shadow.Row(name, equity[-1][1] - shadow.ACCOUNT, trades, shadow._fall(equity),
                      bars[0].day, tuple(equity))  # fmt: skip


def stored(home: Path, now: datetime, day: date) -> tuple[list[shadow.Row], list[str]]:
    """Both Supertrend rows of each studied leveraged line, on its stored hour bars up to `now`,
    each row named for its line; a line with no hour bar on `day` is named. Reads the store only."""
    rows, named = list[shadow.Row](), list[str]()
    for line in STUDIED:
        if line.leverage <= 1:
            continue
        got = store.timed(home / store.LIVE, line, "1h", EARLIEST, now)
        if not got or got[-1].start.date() < day:
            named.append(f"{line.symbol}: hour bars missing on {day}")
            continue
        bars = [Bar(t.start.date(), t.open, t.high, t.low, t.close, t.volume) for t in got]
        rows += [replace(r, name=f"{line.symbol} {r.name}") for r in accounts(line, bars)]
    return rows, named


def accounts(line: Line, bars: Sequence[Bar]) -> tuple[shadow.Row, ...]:
    """The two holdings' rows of the shadow board on a leveraged pounds line; never judged."""
    if line.currency != "GBP" or line.leverage <= 1 or not bars:
        raise ValueError(
            f"{line.symbol}: the Supertrend accounts need a leveraged pounds line and bars"
        )
    both = held(bars)
    with localcontext(ARITHMETIC):
        return (
            _account("supertrend filtered", line, bars, both.filtered),
            _account("supertrend plain", line, bars, both.plain),
        )
