"""One line of review for a closed paper trade, judged by code against its own rule."""

from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import takewhile
from pathlib import Path

from desk import book, book_fills, book_parts2, intraday, lines, orders
from desk.book_fills import RoundTrip
from desk.broker import Fill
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
    buy_cost_checked: bool = True  #: False: the price the buy was sized at is not known


@dataclass(frozen=True)
class WeekCounts:
    """A week of review lines as three counts; no first cause when nothing broke."""

    kept: int
    broken: int
    first_cause: str | None
    unjudged: int = 0  #: closed, its days or size not kept


def week_counts(lines: tuple[ReviewLine, ...]) -> WeekCounts:
    """Count kept and broken trades and the cause that most often came first (ties: earliest)."""
    firsts = [line.causes[0] for line in lines if line.broken and line.causes]
    top = max(firsts, key=firsts.count) if firsts else None
    broken = sum(1 for line in lines if line.broken)
    return WeekCounts(len(lines) - broken, broken, top)


def _day_cause(verb: str, ruled: date, actual: date) -> tuple[str, ...]:
    return () if actual == ruled else (f"{verb} {'late' if actual > ruled else 'early'}",)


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
    words = "broken - " + ", ".join(line.causes) if line.broken else "rules kept"
    return f"{line.symbol}: {words}"


def week_told(counts: WeekCounts) -> str:
    """The week in words: kept, broken, first cause, any not judged, or none closed."""
    owed = ""
    if counts.unjudged:
        trades = "trade" if counts.unjudged == 1 else "trades"
        owed = f"{counts.unjudged} closed {trades} could not be judged: days and size not known."
    if counts.kept + counts.broken == 0:
        return owed or "No closed trade this week."
    cause = (
        f"; the cause that most often came first: {counts.first_cause}"
        if counts.first_cause
        else ""
    )
    told = f"This week {counts.kept} kept their rules and {counts.broken} broke them{cause}."
    return f"{told} {owed}".rstrip()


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


def closed(fills: Iterable[Fill]) -> Iterator[tuple[Fill, Fill, date]]:
    """Each closed trade, a line from held to none: its sale, opening buy and opening day."""
    shares, opened = dict[str, int](), dict[str, Fill]()
    for fill in fills:
        before = shares.get(fill.symbol, 0)
        if before <= 0:
            opened[fill.symbol] = fill
        shares[fill.symbol] = before + fill.quantity
        if before > 0 >= shares[fill.symbol]:
            yield fill, opened[fill.symbol], opened[fill.symbol].day


def _ruled_day(order_id: str) -> date | None:
    """The day an order's own name carries (YYYYMMDD first), or None when it holds none."""
    try:
        return datetime.strptime(order_id[:8], "%Y%m%d").date()
    except ValueError:
        return None


def _over_sized(row: list[str], parts: list[Fill]) -> tuple[Decimal, Decimal] | None:
    """What the buy filled above its sized price, and the model's spread and slippage, in the
    line's money; None when the row kept no such price or the line is not known."""
    known = {line.symbol: line for line in (*intraday.zoo_lines(), *lines.POLLED_LINES)}
    line = known.get(parts[0].symbol)
    if len(row) < len(book_parts2.SIZE_COLUMNS) or line is None:
        return None
    sized, shares = Decimal(row[-1]), sum(f.quantity for f in parts)
    quoted = orders.is_intraday(parts[0].order_id) and line.symbol in orders.QUOTED
    model = orders.charges(line, orders.Leg.BUY, shares, sized, Decimal(1), quoted)
    over = sum((f.quantity * (f.price - sized) for f in parts), Decimal(0))
    return over, model.spread + model.slippage


def _past_lines(ledger: Iterable[Fill], buy: Fill) -> tuple[str, ...]:
    """A desk buy opening a line past the most it may hold, by the shares the gate counts: each
    side's own (book_fills._hold), so a test trade's on the same line are never the desk's."""
    desk, before = book_fills.Side.DESK, list(takewhile(lambda f: f != buy, ledger))
    _, shares, _ = book_fills._hold(({}, Counter(), []), before)
    held = {symbol for (symbol, side), n in shares.items() if side is desk and n > 0}
    new = book_fills.side_of(buy.order_id) is desk and buy.symbol not in held
    return ("lines held",) if new and len(held) >= orders.HOLDINGS else ()


def judged(root: Path, sale: Fill, buy: Fill) -> ReviewLine | None:
    """The closed trade against the ledger; None when a day or the size was not kept, never
    taken as kept. A stop's sale is named after the buy: its day to leave is the day it sold."""
    entry = _ruled_day(buy.order_id)
    exit_ = sale.day if sale.order_id.endswith("-stop") else _ruled_day(sale.order_id)
    row = book_parts2._sizes(root).get(buy.order_id)
    if entry is None or exit_ is None or row is None or not row[1].isdigit():
        return None
    ledger = book.fills(root)
    parts = [
        f for f in ledger if (f.order_id, f.symbol) == (buy.order_id, buy.symbol) and f.quantity > 0
    ]
    shares = sum(f.quantity for f in parts)
    cost = _over_sized(row, parts)
    zero = Decimal(0)  #: the sale's cost and the risk are not kept by trade, so not judged here
    trade = ClosedTrade(
        buy.symbol, entry, buy.day, exit_, sale.day, int(row[1]), shares,
        *(cost or (zero, zero)), zero, zero, zero, _past_lines(ledger, buy),
    )  # fmt: skip
    return replace(review(trade), buy_cost_checked=cost is not None)


def week(root: Path, today: date) -> WeekCounts:
    """The trades closed from this week's Monday to today, counted."""
    monday = today - timedelta(days=today.weekday())
    lines = [
        judged(root, sale, buy)
        for sale, buy, _ in closed(book.fills(root))
        if monday <= sale.day <= today
    ]
    known = tuple(line for line in lines if line is not None)
    return replace(week_counts(known), unjudged=len(lines) - len(known))
