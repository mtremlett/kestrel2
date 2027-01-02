"""One line of review for a closed paper trade, judged by code against its own rule."""

from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import takewhile
from pathlib import Path

from desk import book, book_parts2, intraday, lines, orders, venues
from desk.book_fills import Side, _Held, _hold, side_of
from desk.broker import Fill
from desk.day_zoo import ZOO_DOWN

#: His 27 Dec ruling (RB-1043, orders.PAPER_LINES): from this day the desk may hold twenty lines on
#: paper. A buy before it is held to the five it was made under.
TWENTY_FROM = date(2026, 12, 27)

#: Limits no review judges: the buy gate's own list, each named once, less lines held (judged),
#: and the risk a trade (the record keeps a day's totals alone).
RISK_A_TRADE = "risk a trade"


def not_checked() -> str:
    """The buy gate's limits as the review names them as not checked, each once, read now."""
    named = dict.fromkeys(limit for group in orders.BUY_LIMITS.values() for limit in group)
    return ", ".join([*(x for x in named if x != "lines held"), RISK_A_TRADE])


SAME_DAY = ("stranger", orders.BUYBACK)  #: daily orders named for the day they are sent
CLOSURE = timedelta(days=14)  #: longer than any market has shut for
MISTOLD = date(2026, 12, 31)  #: its weekly count took an order's own day for its due day

#: A line's opening price on a day, off the saved bars; None when that day's bar is not held.
Opening = Callable[[str, date], Decimal | None]


def unread(_symbol: str, _day: date) -> Decimal | None:
    """The opening prices where no bars are given: none known, so a sale needing one is unjudged."""
    return None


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
    exit_kind: str | None = None  #: a sale its rule did not order: its exit is not judged


@dataclass(frozen=True)
class ReviewLine:
    """The review: broken when any rule was broken, whatever the profit; causes in order."""

    symbol: str
    broken: bool
    causes: tuple[str, ...]
    buy_cost_checked: bool = True  #: False: the price the buy was due at is not known
    sale_cost_checked: bool = True  #: False: the price the sale was due at is not known
    nights: tuple[str, ...] = ()  #: each next-open leg's night, told and never judged
    exit_kind: str | None = None  #: go flat, stand-down or its stop: the exit is not judged


@dataclass(frozen=True)
class WeekCounts:
    """A week of review lines as counts; no first cause when nothing broke."""

    kept: int
    broken: int
    first_cause: str | None
    unjudged: int = 0  #: closed, its days or size not kept
    uncosted: int = 0  #: counted, the cost of its buy or its sale not known
    apart: int = 0  #: nothing broke but an exit the rule did not order: neither kept nor broke


def week_counts(lines: tuple[ReviewLine, ...]) -> WeekCounts:
    """Count kept, broken and apart trades and the cause that most often came first (ties:
    earliest). A trade whose only untold part is its exit is apart, whatever its cost."""
    firsts = [line.causes[0] for line in lines if line.broken and line.causes]
    top = max(firsts, key=firsts.count) if firsts else None
    broken = sum(1 for line in lines if line.broken)
    apart = sum(1 for line in lines if line.exit_kind and not line.broken)
    bare = sum(1 for line in lines if not (line.buy_cost_checked and line.sale_cost_checked))
    return WeekCounts(len(lines) - broken - apart, broken, top, uncosted=bare, apart=apart)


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
    return ReviewLine(trade.symbol, bool(causes), causes, exit_kind=trade.exit_kind)


def told(line: ReviewLine) -> str:
    """The review as one plain line to send him: kept, or broken with each cause in order; a
    sale its rule did not order is named as what it was, its exit not judged."""
    if line.exit_kind:
        exit_ = f"{line.exit_kind}, exit not judged"
        return (
            f"{line.symbol}: {exit_}"
            if not line.broken
            else (f"{line.symbol}: broken - " + ", ".join((*line.causes, exit_)))
        )
    if not line.broken:
        return f"{line.symbol}: rules kept"
    return f"{line.symbol}: broken - " + ", ".join(line.causes)


def said(line: ReviewLine | None) -> str:
    """The review without its symbol, then what it did not judge: the limits always, and
    each leg's cost where its price is not kept."""
    if line is None:
        return "its rule's days and size are not known"
    owed = {
        (True, True): "",
        (True, False): "the sale's cost, ",
        (False, True): "the buy's cost, ",
        (False, False): "cost, ",
    }[line.buy_cost_checked, line.sale_cost_checked]
    words = f"{told(line).split(': ', 1)[1]}; not checked: {owed}{not_checked()}"
    return "; ".join((words, *line.nights))


def _tally(week: str, counts: WeekCounts) -> str:
    """The week named, in plain words: kept, broken, apart, the first cause and any it could not
    judge; "" when none closed."""
    owed = ""
    if counts.unjudged:
        trades = "trade" if counts.unjudged == 1 else "trades"
        owed = f"{counts.unjudged} closed {trades} could not be judged: days and size not known."
    if counts.kept + counts.broken + counts.apart == 0:
        return owed
    first, bare = counts.first_cause, counts.uncosted
    cause = f"; the cause that most often came first: {first}" if first else ""
    cost = f"; the cost of {bare} not fully checked" if bare else ""
    apart = f" {counts.apart} apart: their exit was not judged." if counts.apart else ""
    told = f"{week} {counts.kept} kept their rules and {counts.broken} broke them{cause}{cost}."
    return f"{told}{apart} {owed}".rstrip()


def week_told(counts: WeekCounts) -> str:
    """This week's count and the limits it did not judge, or that none closed."""
    told = _tally("This week", counts) or "No closed trade this week."
    judged = counts.kept + counts.broken + counts.apart
    return f"{told} Not checked: {not_checked()}." if judged else told


def put_right(root: Path, sent: Mapping[str, str], opening: Opening = unread) -> str:
    """The false count of MISTOLD put right, to follow a week's words: only when he was sent it
    (sent: each delivered message's words by its name), a recount differs, and no week's message
    has said so since; else ""."""
    was, wrong = sent.get(f"week {MISTOLD}"), f"The count told on {MISTOLD:%d %b} was wrong."
    if was is None or any(wrong in x for name, x in sent.items() if name.startswith("week ")):
        return ""
    now = week(root, MISTOLD, opening)
    same = f"This week {now.kept} kept their rules and {now.broken} broke them" in was
    if same or now.kept + now.broken + now.apart == 0:  #: nothing judged proves no count wrong
        return ""
    return f" {wrong} {_tally('That week', now)}"


def closed(fills: Iterable[Fill]) -> Iterator[tuple[Fill, Fill, date]]:
    """Each closed trade on the ledger, one side's own shares of a line from held to none, told
    apart as the book tells them (_hold): its sale, its opening buy and the day it was opened."""
    state: _Held = ({}, Counter(), [])
    opened = dict[tuple[str, Side], Fill]()
    for fill in fills:
        before = {side: state[1][fill.symbol, side] for side in Side}
        _hold(state, [fill])
        for side, was in before.items():
            key = (fill.symbol, side)
            if was <= 0:
                opened[key] = fill
            if was > 0 >= state[1][key]:
                yield fill, opened[key], opened[key].day


def _line(symbol: str) -> lines.Line | None:
    """The line the desk knows by a symbol, or None."""
    known = {line.symbol: line for line in (*intraday.zoo_lines(), *lines.POLLED_LINES)}
    return known.get(symbol)


def _due_day(order: Fill) -> date | None:
    """The day an order was due to fill: its line's market's next session after the day in its
    name (YYYYMMDD first), the day it was decided; the day in its name itself for an intraday
    order and those of SAME_DAY. None for a name with no day, or a line not known."""
    name, line = order.order_id, _line(order.symbol)
    if line is None:
        return None
    try:
        named = datetime.strptime(name[:8], "%Y%m%d").date()
        if orders.is_intraday(name) or orders.strategy_of(name) in SAME_DAY:
            return named
        return venues.sessions(line.venue, named + timedelta(days=1), named + CLOSURE)[0]
    except ValueError:  #: no day, no strategy, or a year the calendar does not hold
        return None


def _over(parts: list[Fill], due: list[Decimal | None]) -> tuple[Decimal, Decimal] | None:
    """What an order's fills lost against the price each was due at, beside the spread and the
    slippage the cost model assumes for its leg and line, in the line's money; None when a price
    or the line is not known."""
    line = _line(parts[0].symbol)
    prices = [price for price in due if price is not None]
    if line is None or len(prices) < len(parts):
        return None
    quoted = orders.is_intraday(parts[0].order_id) and line.symbol in orders.QUOTED
    over = model = Decimal(0)
    for f, price in zip(parts, prices, strict=True):
        leg = orders.leg_of(f.order_id, f.quantity)
        cost = orders.charges(line, leg, abs(f.quantity), price, Decimal(1), quoted)
        over += f.quantity * (f.price - price)
        model += cost.spread + cost.slippage
    return over, model


def exit_kind(order_id: str) -> str | None:
    """Who ordered a sale its rule did not: go flat, the stand-down or its stop; None for a sale
    by its rule, and for a name with no strategy in it, whose trade _due_day leaves unjudged."""
    if order_id.endswith("-stop"):
        return "its stop"
    try:
        strategy = orders.strategy_of(order_id)
    except ValueError:  #: a name the desk did not make: counted as not judged
        return None
    if strategy.endswith("goflat"):  #: the desk's own, or the test side's (sv_goflat)
        return "go flat"
    return "stand-down" if strategy == ZOO_DOWN else None


def _sale_due(root: Path, sale: Fill, buy: Fill, opening: Opening) -> Decimal | None:
    """The price a closing fill was due at. A stop's: the level kept for it, or the day's opening
    price if lower and it stood overnight. A go flat or stand-down sale's: the opening price of the
    day it filled. A rule's: the close it was decided on (the desk's story) when it filled that
    day, else the opening price of the day it filled. None when a price it needs is not kept."""
    if sale.order_id.endswith("-stop"):
        price, since = book_parts2.levels(root).get(sale.order_id), buy.day
    elif exit_kind(sale.order_id) is not None:
        return opening(sale.symbol, sale.day)
    else:
        made = next((x for x in book.chains(root) if x.order_id == sale.order_id), None)
        if made is None:
            return None
        price, since = made.bar_close, made.bar_day
        if orders.is_intraday(sale.order_id) or since >= sale.day:
            return price
        return opening(sale.symbol, sale.day)  #: filled at a later open
    if price is None or since >= sale.day:
        return price
    first = opening(sale.symbol, sale.day)
    return None if first is None else min(price, first)


def _next_open(buy: Fill) -> bool:
    """A daily buy that filled after the day in its name: its rule buys at the next open."""
    name = buy.order_id
    if orders.is_intraday(name) or orders.strategy_of(name) in SAME_DAY:
        return False
    return buy.day > datetime.strptime(name[:8], "%Y%m%d").date()


def _night(root: Path, parts: list[Fill], opening: Opening, sent: Decimal | None = None) -> str:
    """A next-open leg's night (decision close to the open) and what its fills lost against the
    price at sending: a buy's the price its size was counted at (sent), a sale's the decision
    close. Each is said to be not known where its price is not kept."""
    first = parts[0]
    leg, sign = ("buy", 1) if first.quantity > 0 else ("sale", -1)
    made = next((x for x in book.chains(root) if x.order_id == first.order_id), None)
    shut, opened = made.bar_close if made else None, opening(first.symbol, first.day)
    night = "not known"
    if shut and opened is not None:
        night = f"{shut} to the open {opened}, {(opened / shut - 1) * 100:+.2f}%"
    sent = sent if leg == "buy" else shut
    lost = "the loss on the price at sending not known"
    if sent:
        got = sum((f.quantity * f.price for f in parts), Decimal(0)) / sum(
            f.quantity for f in parts
        )
        move = sign * (got / sent - 1) * 100
        lost = f"{'gained' if move < 0 else 'lost'} {abs(move):.2f}% on {sent} at sending"
    return f"{leg}'s night: {night}; {lost}"


def _past_lines(before: Iterable[Fill], buy: Fill) -> tuple[str, ...]:
    """The lines held limit, when a desk buy opened its line while the desk's own shares, by the
    fills before it, already stood in as many other lines as it may hold; the test trades' lines
    are not counted, nor are their buys judged by the desk's limit."""
    if side_of(buy.order_id) is not Side.DESK:
        return ()
    shares = _hold(({}, Counter(), []), tuple(before))[1]
    others = sum(
        n > 0 and side is Side.DESK and symbol != buy.symbol for (symbol, side), n in shares.items()
    )
    most = orders.PAPER_LINES if buy.day >= TWENTY_FROM else orders.REAL_MONEY_LINES
    return ("lines held",) if others >= most else ()


def judged(root: Path, sale: Fill, buy: Fill, opening: Opening = unread) -> ReviewLine | None:
    """The closed trade's days, size, both prices and lines held at the buy, against what was left
    on the ledger; None when a day, the line or the size is not known. A stop's sale is
    named after the buy, so its rule's day to leave is the day the stop sold."""
    entry = _due_day(buy)
    kind = exit_kind(sale.order_id)
    exit_ = sale.day if kind else _due_day(sale)
    row = book_parts2._sizes(root).get(buy.order_id)
    if entry is None or exit_ is None or row is None or not row[1].isdigit():
        return None
    fills = book.fills(root)
    parts, sold = (
        [f for f in fills if (f.order_id, f.symbol) == (o.order_id, o.symbol)] for o in (buy, sale)
    )
    shares = sum(f.quantity for f in parts)
    sized = Decimal(row[-1]) if len(row) == len(book_parts2.SIZE_COLUMNS) else None
    late = _next_open(buy)
    bought = _over(parts, [opening(f.symbol, f.day) if late else sized for f in parts])
    left = _over(sold, [_sale_due(root, f, buy, opening) for f in sold])
    zero = Decimal(0)  #: the risk is not judged here
    #: the leg further over its model: a cheap buy never excuses a dear sale
    worst = max((c for c in (bought, left) if c), key=lambda c: c[0] - c[1], default=(zero, zero))
    trade = ClosedTrade(
        buy.symbol, entry, buy.day, exit_, sale.day, int(row[1]), shares,
        *worst, zero, zero, zero,
        _past_lines(takewhile(lambda f: f != buy, fills), buy), exit_kind=kind,
    )  # fmt: skip
    nights = [_night(root, parts, opening, sized)] if late else []
    made = next((x for x in book.chains(root) if x.order_id == sale.order_id), None)
    if made and not orders.is_intraday(sale.order_id) and sale.day > made.bar_day:
        nights.append(_night(root, sold, opening))
    return replace(
        review(trade),
        buy_cost_checked=bought is not None,
        sale_cost_checked=left is not None,
        nights=tuple(nights),
    )


def week(root: Path, today: date, opening: Opening = unread) -> WeekCounts:
    """The trades closed from this week's Monday to today, counted."""
    monday = today - timedelta(days=today.weekday())
    lines = [
        judged(root, sale, buy, opening)
        for sale, buy, _ in closed(book.fills(root))
        if monday <= sale.day <= today
    ]
    known = tuple(line for line in lines if line is not None)
    return replace(week_counts(known), unjudged=len(lines) - len(known))
