"""One line of review for a closed paper trade, judged by code against its own rule."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from desk.book_fills import RoundTrip
from desk.orders import Order, Sale


@dataclass(frozen=True)
class ClosedTrade:
    """A closed trade beside what its rule said: days, size and the modelled cost."""

    symbol: str
    ruled_entry: date
    entered: date
    ruled_exit: date
    exited: date
    ruled_shares: int
    shares: int
    cost: Decimal
    modelled_cost: Decimal
    profit: Decimal
    risked: Decimal
    risk_limit: Decimal
    limits_broken: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReviewLine:
    """The review: broken when any rule was broken, whatever the profit; causes in order."""

    symbol: str
    broken: bool
    causes: tuple[str, ...]


@dataclass(frozen=True)
class WeekCounts:
    """A week of review lines as three counts; no first cause when nothing broke."""

    kept: int
    broken: int
    first_cause: str | None


def week_counts(lines: tuple[ReviewLine, ...]) -> WeekCounts:
    """Count kept and broken trades and the cause that most often came first (ties: earliest)."""
    firsts = [line.causes[0] for line in lines if line.broken and line.causes]
    top = max(firsts, key=firsts.count) if firsts else None
    broken = sum(1 for line in lines if line.broken)
    return WeekCounts(len(lines) - broken, broken, top)


def _day_cause(verb: str, ruled: date, actual: date) -> tuple[str, ...]:
    if actual > ruled:
        return (f"{verb} late",)
    return (f"{verb} early",) if actual < ruled else ()


def review(trade: ClosedTrade) -> ReviewLine:
    """Judge the trade on entry day, exit day, size and cost; profit never excuses a break."""
    causes = (
        *_day_cause("entered", trade.ruled_entry, trade.entered),
        *_day_cause("left", trade.ruled_exit, trade.exited),
        *(("wrong size",) if trade.shares != trade.ruled_shares else ()),
        *(("cost over model",) if trade.cost > trade.modelled_cost else ()),
        *(("over its risk limit",) if trade.risked > trade.risk_limit else ()),
        *(f"past the {limit} limit" for limit in trade.limits_broken),
    )
    return ReviewLine(trade.symbol, bool(causes), causes)


def told(line: ReviewLine) -> str:
    """The review as one plain line to send him: kept, or broken with each cause in order."""
    if not line.broken:
        return f"{line.symbol}: rules kept"
    return f"{line.symbol}: broken - " + ", ".join(line.causes)


def week_told(counts: WeekCounts) -> str:
    """The week as one plain sentence: kept, broken and the first cause, or that none closed."""
    if counts.kept + counts.broken == 0:
        return "No closed trade this week."
    cause = (
        f"; the cause that most often came first: {counts.first_cause}"
        if counts.first_cause
        else ""
    )
    return f"This week {counts.kept} kept their rules and {counts.broken} broke them{cause}."


def of_trip(
    trip: RoundTrip, bought: Order, sold: Sale, modelled_cost: Decimal, risk_limit: Decimal
) -> ClosedTrade:
    """A closed round trip beside the buy and the sale it came from, as one trade to review."""
    if bought.session is None or sold.session is None:
        raise ValueError(f"trip {bought.order_id}: an order has no session day to review against")
    shares = trip.buy.quantity
    return ClosedTrade(
        symbol=trip.buy.symbol,
        ruled_entry=bought.session,
        entered=trip.buy.day,
        ruled_exit=sold.session,
        exited=trip.sell.day,
        ruled_shares=bought.quantity,
        shares=shares,
        cost=trip.costs.total,
        modelled_cost=modelled_cost,
        profit=trip.profit,
        risked=(bought.price - bought.stop) * shares * bought.fx,
        risk_limit=risk_limit,
    )
