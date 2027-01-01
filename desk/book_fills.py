"""book_fills - THE BOOK'S FILLS SUMMED: whose each fill is (the desk's, the zoo's or an
incubating rule's side), the shares held, a day's dealing, the round trips and their stories,
the currency's part, and idle cash's interest, each carried on over the fills new since its
last asking (_summed). desk.book gives them to its callers."""

from __future__ import annotations

import operator
from collections import Counter, deque
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from enum import Enum
from functools import cache
from itertools import pairwise
from pathlib import Path
from typing import TypeVar, cast

from desk.book_parts import rates_kept
from desk.book_parts2 import fills
from desk.broker import Fill
from desk.lines import Line
from desk.orders import QUOTED, Charges, charges, is_intraday, is_zoo, leg_of, strategy_of
from desk.store import Bar

T = TypeVar("T")
Row = TypeVar("Row")


@dataclass(frozen=True)
class RoundTrip:
    buy: Fill
    sell: Fill
    gross: Decimal  #: pounds, before costs
    costs: Charges  #: pounds, every cost of both legs, line by line
    profit: Decimal  #: pounds, gross less every cost


INC = "inc_"  #: the front of every incubating rule's strategy name: its own side of the book


def kind(order_id: str) -> str:
    """The side of the book an order, or the stop it left, belongs to: the zoo's (orders.is_zoo),
    the incubation's (its strategy part begins INC) or the desk's own."""
    return _kind(order_id)


@cache  #: read once: an old order is asked whose it is day after day (there are no more than fills)
def _kind(order_id: str) -> str:
    if is_zoo(order_id):
        return "zoo"
    return "inc" if order_id.split("-")[1:2] and order_id.split("-")[1].startswith(INC) else "desk"


class Side(Enum):
    """WHOSE A FILL OR HOLDING IS, decided once, from the order id (his 22 Nov ruling): the zoo's
    (orders.is_zoo), an INCUBATE rule's (kind), or the desk's own."""

    DESK = "desk"
    ZOO = "zoo"
    INC = "inc"


def side_of(order_id: str) -> Side:
    """The side an order, a fill or the stop it left falls on."""
    return _side(order_id)


@cache
def _side(order_id: str) -> Side:
    return Side(kind(order_id))


Parts = tuple[tuple[Side, int], ...]  #: whose shares one fill moves: each side's, signed
_Held = tuple[dict[str, Side], Counter[tuple[str, Side]], list[tuple[Fill, Side]]]
#: the holders' state, beside it the day's money and worth: each side's shares, each fill's parts
_Days = tuple[_Held, Counter[tuple[str, Side]], list[tuple[Fill, Parts]]]


def _take(shares: Counter[tuple[str, Side]], f: Fill, own: Side) -> Parts:
    """One fill on the shares held, its own side's first: a sale takes shares held (past its
    side's it takes the others', as go flat's), a buy first repays a side held below none (a
    short's buy-back). Each side's part of it, the rest on its own."""
    way, left = 1 if f.quantity < 0 else -1, -f.quantity
    moved = Counter[Side]()
    for s in sorted(Side, key=lambda s: s is not own):
        took = way * min(abs(left), max(way * shares[f.symbol, s], 0))
        shares[f.symbol, s], left = shares[f.symbol, s] - took, left - took
        moved[s] -= took
    shares[f.symbol, own] -= left  #: a buy's shares, or a sale past every side's on its own
    moved[own] -= left
    return tuple((s, n) for s, n in moved.items() if n)


def _hold(state: _Held, new: Sequence[Fill]) -> _Held:
    """The holders' state carried on over fills: each line's side, each side's own shares of it (a
    fill's by its id, a stop's sale by its buy's; _take), and each fill's line's side."""
    held, shares, out = state
    for f in new:
        if f.quantity > 0 and sum(shares[f.symbol, s] for s in Side) <= 0:
            held[f.symbol] = side_of(f.order_id)
        _take(shares, f, side_of(f.order_id))
        out.append((f, held.setdefault(f.symbol, Side.DESK)))
    return state


def _carry(state: _Days, new: Sequence[Fill]) -> _Days:
    """_hold, and beside it whose part of each fill the day's money and worth are: _take's, save
    that a stranger's shares adopted onto a held line are the holder's."""
    holding, days, parts = state
    for f in new:
        _hold(holding, [f])
        own = side_of(f.order_id)
        if f.order_id.split("-")[1:2] == ["stranger"]:  #: book_parts2.adopt's
            owning = (s for s in (holding[0][f.symbol], *Side) if days[f.symbol, s] > 0)
            own = next(owning, own)
        parts.append((f, _take(days, f, own)))
    return state


def holders(root: Path) -> Sequence[tuple[Fill, Side]]:
    """Each fill of the ledger with the side its shares are: a buy's sender's, and a sale's (the
    zoo's yield, go flat, a stop) the side whose shares it sells, so a side's cash and its
    holdings' worth always split by one key. One sale of two sides' shares comes once for each.
    Shares a stranger's buy adds to a held line are its holder's."""
    return [(f, s) for f, parts in _holding(root)[2] for s, _ in parts]


def _holding(root: Path) -> _Days:
    """The holders' state over the whole ledger (_carry), carried on from its last asking."""

    def fresh(ledger: tuple[Fill, ...]) -> _Days:
        return _carry((({}, Counter(), []), Counter(), []), ledger)

    return _summed(("holders", root), fills(root), fresh, _carry)


def owners(root: Path, upto: date = date.max, counted: int | None = None) -> dict[str, Side]:
    """The side of each line, by the last buy's that opened it, among the fills dated by upto (the
    first counted of them, if given): the one owner a holding gap is named by."""
    seen = [(f, s) for f, s in _holding(root)[0][2] if f.day <= upto][:counted]
    return {f.symbol: s for f, s in seen}


def shares_of(
    root: Path, one: Side, upto: date = date.max, counted: int | None = None
) -> Counter[str]:
    """One side's own shares of each line at a day's end (of counted, the first fills), by the
    same parts its money is made of, so the sides add up to the whole."""
    held = Counter[str]()
    for f, parts in [p for p in _holding(root)[2] if p[0].day <= upto][:counted]:
        for s, n in parts:  #: no call for each old fill: a day's work stays flat
            if s is one:
                held[f.symbol] += n
    return held


def side(root: Path, held: Mapping[str, int], order_id: str) -> dict[str, int]:
    """THREE SIDES STAND APART (his 22 Nov ruling, the zoo; incubation): of the lines held, those of
    the order's own side (kind), each its side's own shares (_hold), so a line the desk and the zoo
    both hold counts apart on each; shares held that no fill gives a side are the desk's. The gate
    counts a buy's holdings and room by it; a sale (its rule's, a stop's or go flat's) meets the
    whole book, so every share can be sold."""
    return own(root, held, side_of(order_id))


def own(root: Path, held: Mapping[str, int], one: Side) -> dict[str, int]:
    """Of the lines held, each one side's own shares (_hold); shares no fill gives a side are the
    desk's (side)."""
    shares = _holding(root)[0][1]
    unowned = {s: n - sum(shares[s, on] for on in Side) for s, n in held.items()}
    mine = {s: shares[s, one] + (unowned[s] if one is Side.DESK else 0) for s in held}
    return {symbol: n for symbol, n in mine.items() if n > 0}


def summed(root: Path, upto: date = date.max, counted: int | None = None) -> Counter[str]:
    """Each line's shares by the ledger's fills, below none if sold short; of counted, the first."""
    held = Counter[str]()
    for fill in [f for f in fills(root) if f.day <= upto][:counted]:
        held[fill.symbol] += fill.quantity
    return held


def positions(root: Path, upto: date = date.max, *, counted: int | None = None) -> dict[str, int]:
    """What the desk holds, or held at a day's end (summed); one sold short is day.short's fault."""
    return {s: n for s, n in sorted(summed(root, upto, counted).items()) if n > 0}


def given(
    root: Path, lines: Iterable[Line], upto: date = date.max, counted: int | None = None
) -> tuple[dict[Line, int], tuple[str, ...]]:
    """THE LINES HELD at a day's end (positions), each by its Line of those given (LINES'), and
    apart the symbols held that have left them: the one place such a line is found, which the
    day's record names (day_money.LEFT_LINES), never looks up and never prices, so one line never
    ends every line's record (9 Dec, pattern 20)."""
    known, held = {line.symbol: line for line in lines}, positions(root, upto, counted=counted)
    gone = tuple(s for s in held if s not in known)
    return {known[s]: n for s, n in held.items() if s in known}, gone


def dealt(
    root: Path, lines: Iterable[Line], day: date, last: date, counted: int, only: Side | None = None
) -> tuple[Decimal, Charges]:
    """A DAY'S DEALING, in pounds: sales less buys and every cost of the fills its record is the
    first to count: those dated after the last record's day, and any that came late; of one
    side's fills alone if only names it. A fill of a line held that has left LINES is left out
    (given): the record names that line and withholds its profit; any other line not given is
    refused (_priced), as its money cannot be counted."""
    ledger, lines = fills(root), tuple(lines)
    gone = given(root, lines, day)[1]
    old = [fill for fill in ledger if fill.day <= last]
    if len(old) < counted:
        raise ValueError(f"the ledger holds {len(old)} fills by {last}, fewer than the {counted}")
    fresh = old[counted:] + [fill for fill in ledger if last < fill.day <= day]
    #: one side's part of each fill, by its id alone: a Side in a key is a call each old fill
    sided = {f.execution_id: n for f, parts in _holding(root)[2] for s, n in parts if s is only}
    mine = [
        (f, f.quantity if only is None else sided.get(f.execution_id, 0))
        for f in fresh
        if f.symbol not in gone
    ]
    mine = [(f, shares) for f, shares in mine if shares]
    priced = _priced(root, lines, [f for f, _ in mine])
    return _moved(priced, mine, Decimal(0), Charges(*(Decimal(0),) * 5))


def _moved(
    pounds: Callable[[Fill, int], tuple[Decimal, Charges] | None],
    moved: Iterable[tuple[Fill, int]],
    cash: Decimal,
    costs: Charges,
) -> tuple[Decimal, Charges]:
    """The sales less buys and every cost, in pounds, of the shares of each fill given (signed,
    with the fill's share of its costs), added to cash and costs so far; a fill owed its rate is
    left out (_rate_owed names it), never priced at a guess."""
    for fill, shares in moved:
        if (priced := pounds(fill, abs(shares))) is None:
            continue
        value, fee = priced
        cash, costs = cash + (value if shares < 0 else -value), costs + fee
    return cash, costs


def _whole(ledger: Iterable[Fill]) -> Iterable[tuple[Fill, int]]:
    """Each fill with all its shares (_moved)."""
    return ((f, f.quantity) for f in ledger)


def _priced(
    root: Path, lines: Iterable[Line], ledger: Iterable[Fill] | None = None
) -> Callable[[Fill, int], tuple[Decimal, Charges] | None]:
    """How the ledger's fills are priced in pounds: at the day's kept rate, by the cost model;
    None for a fill on a day with no rate kept (owed, 7 Dec: it never stops the book); a fill of a
    line the desk was not given, of the ledger's or of those named, is refused."""
    known, rates = {line.symbol: line for line in lines}, rates_kept(root)
    asked = fills(root) if ledger is None else ledger
    if unknown := sorted({fill.symbol for fill in asked} - set(known)):
        raise ValueError(f"the ledger trades lines the desk was not given: {unknown}")

    def pounds(fill: Fill, shares: int) -> tuple[Decimal, Charges] | None:
        """The fill's value and its share of the fill's costs, both for shares, in pounds."""
        line = known[fill.symbol]
        if (fx := rates.get((fill.day, line.currency))) is None:
            return None
        leg, whole = leg_of(fill.order_id, fill.quantity), abs(fill.quantity)
        #: an intraday fill on a line with a quoted spread pays it; one booked without stays so
        quoted = is_intraday(fill.order_id) and line.symbol in QUOTED
        fee = charges(line, leg, whole, fill.price, fx, quoted).part(shares, whole)
        return fill.price * shares * fx, fee

    return pounds


def _unrated(root: Path, lines: Iterable[Line]) -> frozenset[tuple[date, str]]:
    """The (day, currency) pairs the ledger's fills stand on with no rate kept: a sum carried on
    is stamped with them, so a rate kept later has it summed afresh, and only then."""
    money, rates = {line.symbol: line.currency for line in lines}, rates_kept(root)
    stood = {(f.day, money[f.symbol]) for f in fills(root) if f.symbol in money}
    return frozenset(stood - rates.keys())


def _rate_owed(root: Path, lines: Iterable[Line]) -> tuple[str, ...]:
    """The execution ids of the fills on a day with no rate kept for their currency: booked in
    their own currency and priced the day its rate is kept; every other fill is counted. A fill
    of a line the desk was not given owes no rate: the record's fault (day_money.LEFT_LINES)."""
    asked = tuple(lines)
    money, owed = {line.symbol: line.currency for line in asked}, _unrated(root, asked)
    return tuple(f.execution_id for f in fills(root) if (f.day, money.get(f.symbol)) in owed)


#: EACH SUM OVER THE LEDGER as it was last asked, by its kind and terms, for the asking desk alone
#: (27 Nov: a SimCity day priced every fill again for the round trips and the interest, so its
#: work grew with the fills behind it). A ledger that begins with the very fills of the last
#: (read_once grows it by its new fills alone) is summed on from there; any other afresh.
_SUMS: dict[tuple[object, ...], tuple[tuple[object, ...], object]] = {}


def _summed(
    key: tuple[object, ...],
    ledger: tuple[Row, ...],
    fresh: Callable[[tuple[Row, ...]], T],
    more: Callable[[T, Sequence[Row]], T | None],
) -> T:
    """The sum under key (its kind, the desk, its terms) carried on over the fills since its last
    asking by more, or afresh where more cannot (None) or the ledger is not the last one grown.
    None is kept while it sums, so one that raises leaves none half-done; another desk's go."""
    for other in [k for k in _SUMS if k[1] != key[1]]:
        del _SUMS[other]
    seen, total = _SUMS.pop(key, None), None
    if seen and len(seen[0]) <= len(ledger) and all(map(operator.is_, seen[0], ledger)):
        total = more(cast(T, seen[1]), ledger[len(seen[0]) :])
    total = fresh(ledger) if total is None else total
    _SUMS[key] = (ledger, total)
    return total


def conformance_cost(root: Path, lines: Iterable[Line]) -> Decimal:
    """THE CONFORMANCE COST, apart from the desk's profit: the ledger's money moved, less costs."""
    moved, costs = dealt(root, lines, date.max, date.min, 0)
    return moved - costs.total


Lots = dict[str, deque[tuple[Fill, int]]]


def round_trips(root: Path, lines: Iterable[Line], *, strict: bool = True) -> tuple[RoundTrip, ...]:
    """Each sale matched with the buys it closes, oldest first, in pounds after every cost (shares
    sold past them stay open short, day.short's fault, until a buy closes them: its buy-back),
    carried on over the fills since (_summed). Not strict: a line not given has its trips left out,
    never refused."""
    known = tuple(lines)
    names = {line.symbol for line in known}
    ledger = tuple(f for f in fills(root) if strict or f.symbol in names)

    def more(
        made: tuple[Lots, list[RoundTrip]], ledger: Sequence[Fill]
    ) -> tuple[Lots, list[RoundTrip]]:
        opened, trips = made
        pounds = _priced(root, known, ledger)
        for fill in ledger:
            lots, left = opened.setdefault(fill.symbol, deque()), abs(fill.quantity)
            while left > 0 and lots and (lots[0][0].quantity > 0) is not (fill.quantity > 0):
                lot, open_shares = lots.popleft()  #: the oldest lot the other way, long or short
                shares = min(open_shares, left)
                if open_shares > shares:
                    lots.appendleft((lot, open_shares - shares))
                left -= shares
                buy, sale = (lot, fill) if fill.quantity < 0 else (fill, lot)
                if (paid_for := pounds(buy, shares)) is None or (
                    sold_for := pounds(sale, shares)
                ) is None:
                    continue  #: a leg owed its rate: no trip until it is kept (_rate_owed)
                (paid, bought), (got, sold) = paid_for, sold_for
                gross, costs = got - paid, bought + sold
                bought_leg, sold_leg = (
                    replace(buy, quantity=shares),
                    replace(sale, quantity=-shares),
                )
                trips.append(RoundTrip(bought_leg, sold_leg, gross, costs, gross - costs.total))
            if left:
                lots.append((fill, left))
        return opened, trips

    def fresh(ledger: tuple[Fill, ...]) -> tuple[Lots, list[RoundTrip]]:
        return more((Lots(), list[RoundTrip]()), ledger)

    return tuple(_summed(("trips", root, known, _unrated(root, known)), ledger, fresh, more)[1])


Rate = Callable[[str, date], Decimal]


def currency_gain(lines: Iterable[Line], trips: Iterable[RoundTrip], rate: Rate) -> Decimal:
    """CURRENCY APART FROM TRADING (BIC-04): the pounds the trips gained or lost because the
    currency moved between the buy's day and the sale's: shares sold times the sale's price
    times the change in the caller's rate. A trip's gross less this is its trading profit."""
    currency = {line.symbol: line.currency for line in lines}
    return sum(
        (
            -t.sell.quantity
            * t.sell.price
            * (rate(currency[t.sell.symbol], t.sell.day) - rate(currency[t.buy.symbol], t.buy.day))
            for t in trips
        ),
        Decimal(0),
    )


def open_currency_gain(
    root: Path, lines: Iterable[Line], prices: Mapping[str, Decimal], day: date, rate: Rate
) -> Decimal:
    """CURRENCY ON OPEN HOLDINGS (BIC-04): what the shares still held, the newest buys (sales
    close the oldest), have gained or lost at today's price from the currency's move since the
    buy's day, apart from the price's own."""
    money, total, ledger = {x.symbol: x.currency for x in lines}, Decimal(0), fills(root)
    for symbol, held in positions(root, day).items():
        for buy in (f for f in reversed(ledger) if f.symbol == symbol and f.quantity > 0):
            shares, held = min(held, buy.quantity), held - min(held, buy.quantity)
            move = rate(money[symbol], day) - rate(money[symbol], buy.day)
            total += shares * prices[symbol] * move
    return total


@dataclass(frozen=True)
class _Earned:
    """The interest summed to a day's end (last), the cash and costs the day ended with, and the
    fills dated after it, by day, still to be taken in."""

    last: date
    cash: Decimal
    costs: Charges
    total: Decimal
    due: Mapping[date, tuple[Fill, ...]]


def interest(
    root: Path, lines: Iterable[Line], capital: Decimal, annual: Decimal, first: date, last: date
) -> Decimal:
    """INTEREST ON IDLE CASH (BIC-03): each day from first to last, the capital less what the
    ledger has spent by its end (costs too), if positive, earns annual / 365 of itself. The days
    from one fill's day to the next hold the same cash, so their day's earning is found once and
    added for each, the very sum a day at a time gives. Asked again for a later last, the sum is
    carried on from the last asking (_summed), the same earnings added in the same order, while
    the fills since are dated after the days summed (27 Nov: SimCity asks every day)."""
    known = tuple(lines)

    def more(was: _Earned, ledger: Sequence[Fill]) -> _Earned | None:
        if last < was.last or any(fill.day <= was.last for fill in ledger):
            return None  #: an earlier day asked, or a fill dated in the days summed: afresh
        due = {day: list(dated) for day, dated in was.due.items()}
        for fill in ledger:
            due.setdefault(fill.day, []).append(fill)
        pounds, start, end = (
            _priced(root, known, ledger),
            was.last + timedelta(days=1),
            last + timedelta(days=1),
        )
        cash, costs, total = was.cash, was.costs, was.total
        turns = [start, *sorted(d for d in due if start < d <= last), end] if start < end else []
        for day, until in pairwise(turns):
            cash, costs = _moved(pounds, _whole(due.pop(day, ())), cash, costs)
            earned = max(capital + cash - costs.total, Decimal(0)) * annual / 365
            for _ in range((until - day).days):
                total += earned
        kept = {day: tuple(dated) for day, dated in due.items()}
        return _Earned(max(last, was.last), cash, costs, total, kept)

    def fresh(ledger: tuple[Fill, ...]) -> _Earned:
        """From the day before first, with the cash the fills before it left, by their days."""
        before = sorted((f for f in ledger if f.day < first), key=lambda f: f.day)
        cash, costs = _moved(_priced(root, known, before), _whole(before), Decimal(0), _NONE)
        begun = _Earned(first - timedelta(days=1), cash, costs, Decimal(0), {})
        due = [f for f in ledger if f.day >= first]
        if (summed := more(begun, due)) is not None:
            return summed
        return replace(begun, due={f.day: tuple(g for g in due if g.day == f.day) for f in due})

    key = ("interest", root, known, capital, annual, first, _unrated(root, known))
    return _summed(key, fills(root), fresh, more).total


_NONE = Charges(*(Decimal(0),) * 5)


def attributed(
    trips: Iterable[RoundTrip], by: Callable[[RoundTrip], object]
) -> dict[object, Decimal]:
    """THE PROFIT TOLD APART (TRD-12): pounds after every cost summed under what the key says of a
    trip: its strategy (the buy's order id), its line, the days it was held, its costs."""
    total: dict[object, Decimal] = {}
    for trip in trips:
        total[by(trip)] = total.get(by(trip), Decimal(0)) + trip.profit
    return total


@dataclass(frozen=True)
class Story:
    """A TRADE'S WHOLE STORY (TRD-11, DQ-08): the trip, its signal's strategy and session, read
    from the buy's order id, and the bar that signal read: the line's last bar before the buy."""

    strategy: str
    bar: Bar
    trip: RoundTrip
    held: int  #: calendar days from the buy to the sale


def told(trips: Iterable[RoundTrip], archive: Mapping[Line, Sequence[Bar]]) -> tuple[Story, ...]:
    """Each trip's story, in the ledger's order; a buy whose line has no earlier bar is refused."""
    bars, stories = {line.symbol: days for line, days in archive.items()}, []
    for trip in trips:
        buy = trip.buy
        if not (read := [bar for bar in bars.get(buy.symbol, ()) if bar.day < buy.day]):
            raise ValueError(f"{buy.order_id}: {buy.symbol} has no bar before {buy.day}")
        held = (trip.sell.day - buy.day).days
        stories.append(Story(strategy_of(buy.order_id), read[-1], trip, held))
    return tuple(stories)
