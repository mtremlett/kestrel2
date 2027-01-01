"""orders - AN ORDER, SIZED FROM THE ONE CAPITAL NUMBER (desk.orders_size). It cannot exist
without its stop (desk.orders_stop), and the one pre-trade gate reads the same capital number as
the sizer; both modules' names are passed on from here, so no caller changes. THE ONE COST MODEL:
every cost of a leg, line by line, for whoever prices a buy, a sale or a stop's sale. AND THE
ONE ROUNDING POLICY for what is published of it."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from enum import Enum
from operator import attrgetter
from typing import TYPE_CHECKING

from desk.lines import Line
from desk.orders_parts import BROKER as BROKER
from desk.orders_parts import CONVERSION as CONVERSION
from desk.orders_parts import FEES as FEES
from desk.orders_parts import QUOTED as QUOTED
from desk.orders_parts import STOP_SLIPS as STOP_SLIPS
from desk.orders_parts import _Fee, assumed
from desk.orders_parts2 import Refused as Refused
from desk.orders_parts2 import _apart, _within_limits, _within_underlying, daily_moves
from desk.orders_size import FIVE_TIMES, Sizing, most, risk_cap, room
from desk.orders_size import HOLDINGS as HOLDINGS
from desk.orders_size import LIQUIDITY as LIQUIDITY
from desk.orders_size import RISK as RISK
from desk.orders_size import TRADED_DAYS as TRADED_DAYS
from desk.orders_size import traded_value as traded_value
from desk.orders_stop import STOP_FALL as STOP_FALL
from desk.orders_stop import ZOO_ATRS as ZOO_ATRS
from desk.orders_stop import ZOO_WINDOW as ZOO_WINDOW
from desk.orders_stop import Ranged as Ranged
from desk.orders_stop import atr as atr
from desk.orders_stop import stop_of
from desk.orders_stop import stop_under as stop_under
from desk.orders_stop import zoo_level as zoo_level
from desk.risk import (
    BUYS_PER_LINE_PER_DAY,
    SWING_DAYS,
    AtRisk,
    Exposure,
    Standing,
    fall_limit,
    five_times_refusal,
    open_risk_limit,
    restart_refused,
)
from desk.store import Bar
from desk.strategy import Action, Decision

if TYPE_CHECKING:
    from desk.broker import Fill

Schedule = Mapping[tuple[str, str], _Fee]  #: the broker's fees by a line's venue and currency
moves = daily_moves  #: the daily returns the correlation gate reads (orders_parts2)

#: STP-10, the one home (R-RUNGS-11, docs/DECISIONS.md): the most of the capital one holding may
#: lose when a gap jumps its stop; the stop alone risks STOP_FALL / HOLDINGS of it (2%).
GAP_LOSS = Decimal("0.05")
#: RB-888: a buy's price older than this many bars of its line is refused, a sale's told
STALE_BARS = 2
#: His 22 Dec ruling (NORTH_STAR T8, root-blocker row 633): the five buy one share a line, on a
#: buy decided on this session or later; an earlier buy keeps the size its room gave it.
ONE_SHARE_FROM = date(2026, 12, 22)
#: The most lines held at once with real money (his 13 Nov ruling); on paper four times that
#: (his 27 Dec, RB-1043), still a fifth of the capital a line. The one send holds any broker but
#: the paper ones to the five (book._lines_held).
REAL_MONEY_LINES = HOLDINGS
PAPER_LINES = 4 * REAL_MONEY_LINES


@dataclass(frozen=True)
class Settings:
    capital: Decimal  #: pounds the desk may use; nothing else holds this number
    #: The loss and order-rate limits (R-RUNNER-156, docs/DECISIONS.md): a share of the capital
    #: lost in a day or in a week, and the new lines entered in a day, each past which the gate
    #: refuses a new entry.
    #: His Wed 02 Dec 18:3x, paper only (docs/DECISIONS.md): "loosen the limit to allow
    #: trading tomorrow ... increase the limit to 400": 4% a day (was 2%), 10% a week (was 5%).
    day_loss: Decimal = Decimal("0.04")
    week_loss: Decimal = Decimal("0.10")
    new_lines: int = 4
    #: AG-05 as amended (his 4 Dec ruling): "at most 15% below the high"; at or past this share of
    #: the capital below the book's highest point the gate refuses every new entry.
    peak_fall: Decimal = Decimal("0.15")
    #: R-RUNNER-158 (docs/DECISIONS.md): the most of the capital one underlying market may
    #: control, a leveraged line counted at its exposure; past it the gate refuses a buy.
    underlying: Decimal = Decimal("0.40")
    #: The most two held lines' daily returns may move together (Pearson, -1 to 1): a buy
    #: correlated past it with a line held is refused (canon B1, docs/DECISIONS.md); above 1 it
    #: never refuses.
    correlation: Decimal = Decimal("0.90")
    #: O236 (d): the book's open risk, each line's shares x (price - its stop), stays within this
    #: share of the capital; a buy that would take it past is refused.
    open_risk: Decimal = Decimal("0.03")
    holdings: int = HOLDINGS  #: the parts the capital is cut in; one line's room is a part
    lines: int = PAPER_LINES  #: the most lines held at once, the desk's and the zoo's own
    fees: Schedule | None = None  #: the broker's fees a buy is sized under; None is today's (FEES)
    #: His 22 Dec (root-blocker row 633): the most shares of one line a buy holds it to, held
    #: shares counted; None sizes by the room alone.
    shares: int | None = None
    apart: tuple[str, ...] = ()  #: lines a buy stands apart from, held or not: the holding's
    #: The desk's one capital, all three sides' together (his 29 Dec, no borrowing), set by the
    #: day's one send: book._within_pot holds a buy to it; None checks nothing.
    pot: Decimal | None = None
    #: The capital the one-market cap (underlying) is a share of, set by a judged strategy's ticket
    #: alone: the desk's, never the small pot it is sized in (RB-789); None is this capital.
    market_capital: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.capital.is_finite() or self.capital <= 0:
            raise ValueError(f"a capital of {self.capital} pounds")
        if not 0 < self.peak_fall <= 1:
            raise ValueError(f"a fall limit of {self.peak_fall}")
        if self.correlation <= 0:
            raise ValueError(f"a correlation cap of {self.correlation}")
        if not (0 < self.day_loss <= self.week_loss <= 1) or min(self.new_lines, self.lines) < 1:
            raise ValueError(f"limits of {self.day_loss}, {self.week_loss} and {self.new_lines}")
        if self.shares is not None and self.shares < 1:
            raise ValueError(f"a share limit of {self.shares}")


#: The buy gate's list: each function the gate reaches that refuses, with a few words for each
#: refusal, in the order it raises them. The deep night names the ones its promises do not judge.
BUY_LIMITS: dict[str, tuple[str, ...]] = {
    "gate": ("lines held", "room"),
    "_shares": ("sales past the shares held", "buys of a short line"),
    "_priced": ("stale price",),
    "_above_stop": ("price at or under the stop",),
    "_near_market": ("price far above the market",),
    "_bought_often": ("buys a line too often in a day",),
    "_within_standing": ("fall from the book's high", "restart after a fall"),
    "_within_limits": ("loss limits", "new lines a day"),
    "_within_restart_size": ("size after a fall",),
    "_within_underlying": ("underlying market",),
    "_apart": ("told apart", "correlation"),
    "_calm": ("swing not judged", "five-times swing"),
    "_within_five_times": ("five-times holdings",),
    "_liquid": ("liquidity",),
    "_within_open_risk": ("open risk",),
}
#: the three of those limits the night's promises judge (simcity._cost_and_limits), in words
PROMISES_JUDGE = frozenset({"loss limits", "room", "open risk"})
UNJUDGED_HEAD = "Limits of the buy gate no promise of this night judges: "


def unjudged() -> str:
    """THE LIMITS LEFT UNJUDGED: each word of the buy gate's list (BUY_LIMITS) that no promise
    judges, once each, in the list's order, read when it prints."""
    said = dict.fromkeys(words for each in BUY_LIMITS.values() for words in each)
    return UNJUDGED_HEAD + ", ".join(words for words in said if words not in PROMISES_JUDGE) + "."


def five_room(settings: Settings, session: date) -> Settings:
    """The settings one of the five's buys, decided on `session`, is sized under: one share a line
    from ONE_SHARE_FROM on, the room's own before. The one home, read by the day and the replay."""
    return replace(settings, shares=1) if session >= ONE_SHARE_FROM else settings


def _whole(kind: str, order_id: str, shares: int) -> None:
    """Refuses a part of a share, naming the order or the sale."""
    if shares % 1:
        raise ValueError(f"{kind} {order_id}: {shares} is not a number of whole shares")


#: how old a live price was when it was read, from the end of its bar, and that bar's width
Aged = tuple[timedelta, timedelta]


@dataclass(frozen=True)
class Order:
    """An order to buy, at the price and rate it was sized at. Its stop is set before it
    exists, below that price, or the order does not exist."""

    order_id: str
    line: Line
    quantity: int
    price: Decimal  #: in the line's currency
    fx: Decimal  #: pounds per unit of the line's currency
    stop: Decimal
    #: The session the order is dated (R-PAPER-35); None until every constructor sets it.
    session: date | None = field(default=None, kw_only=True, compare=False)
    #: The live price when the order is sent (R-RUNNER-407); None where none was read.
    market: Decimal | None = field(default=None, kw_only=True, compare=False)
    #: How old that live price was (RB-789), for the gate; None where its reader told no age.
    aged: Aged | None = field(default=None, kw_only=True, compare=False)
    #: A limit order's price; None is a market order, as every order is today.
    limit: Decimal | None = field(default=None, kw_only=True)
    #: The limits size() cut its shares by; None on an order made any other way.
    sized: Sizing | None = field(default=None, kw_only=True, compare=False)
    #: The pounds the holding's full sizing (balanced.py) allows this buy: the line's fifth and the
    #: open-risk cap do not apply to it; None for every other buy, which keeps both.
    full_pounds: Decimal | None = field(default=None, kw_only=True, compare=False)
    at_close: bool = field(default=False, kw_only=True)  #: fills at the close, not at once: RB-1034

    def __post_init__(self) -> None:
        _whole("order", self.order_id, self.quantity)
        if self.limit is not None and (self.limit <= 0 or self.at_close):
            why = ", but an order for the close takes no limit" if self.at_close else ""
            name = f"order {self.order_id} on {self.line.symbol}"
            raise ValueError(f"{name}: limit {self.limit}{why}")
        if self.quantity <= 0 or not 0 < self.stop < self.price:
            raise ValueError(f"order {self.order_id}: needs shares, and a stop below its price")
        #: pounds per unit, so never over 1 (dollars per pound), and a pound is exactly 1
        if not 0 < self.fx <= 1 or (self.line.currency == "GBP" and self.fx != 1):
            raise ValueError(
                f"order {self.order_id}: {self.line.currency} at an exchange rate of {self.fx}"
            )


@dataclass(frozen=True)
class Sale:
    """An order to sell shares of a line the book holds, at the market."""

    order_id: str
    line: Line
    quantity: int
    session: date | None = field(default=None, compare=False)  #: as Order.session
    limit: Decimal | None = field(default=None, kw_only=True)  #: as Order.limit

    def __post_init__(self) -> None:
        _whole("sale", self.order_id, self.quantity)
        if self.quantity <= 0 or (self.limit is not None and self.limit <= 0):
            raise ValueError(f"sale {self.order_id}: needs shares to sell, at a limit above 0")


class Leg(Enum):
    """One side of a trade, as the cost model prices it."""

    BUY = "bought"
    SALE = "sold at the market"
    STOP = "sold by the stop resting at the broker"


_TRIP = (Leg.BUY, Leg.SALE)


@dataclass(frozen=True)
class Charges:
    """Every cost of a leg, or of legs added together, in pounds: none can be left out."""

    commission: Decimal  #: the broker's, and the regulators' fees it passes on with a US sale
    spread: Decimal  #: half of it, lost at each leg against the price the market showed
    slippage: Decimal  #: what the fill loses beyond the spread; more when a stop sells
    currency: Decimal  #: the conversion of the money moved, on a line not in pounds
    uk_taxes: Decimal  #: on a purchase, the part of its value the line states (Line.uk_tax)

    @property
    def amounts(self) -> tuple[Decimal, ...]:
        """The lines in their order, as they are kept: read off, not deep-copied as astuple does
        (27 Nov: adding up every fill's costs that way was a third of a SimCity day's work)."""
        return _AMOUNTS(self)

    @property
    def total(self) -> Decimal:
        return sum(self.amounts, Decimal(0))

    def __add__(self, other: Charges) -> Charges:
        return Charges(*(a + b for a, b in zip(self.amounts, other.amounts, strict=True)))

    def part(self, shares: int, of: int) -> Charges:
        """The share of a fill's costs that some of its shares carry."""
        return Charges(*(a * shares / of for a in self.amounts))

    def published(self) -> Charges:
        """Each line as it is published: rounded once, by the one policy (pennies)."""
        return Charges(*map(pennies, self.amounts))


_AMOUNTS = attrgetter(*Charges.__dataclass_fields__)


def pennies(amount: Decimal) -> Decimal:
    """THE ONE ROUNDING POLICY. Money is carried exact and rounded once, where it is
    published: to the penny, a half going to the even penny so that many days lean no way."""
    return amount.quantize(Decimal("0.01"), ROUND_HALF_EVEN)


def leg_of(order_id: str, shares: int) -> Leg:
    """The leg a fill is, from the shares it added to the book and the id it carries: a
    stop's sale carries the id of the order that left the stop, with "-stop"."""
    if shares > 0:
        return Leg.BUY
    return Leg.STOP if order_id.endswith("-stop") else Leg.SALE


def charges(
    line: Line,
    leg: Leg,
    shares: int,
    price: Decimal,
    fx: Decimal,
    quoted: bool = False,
    fees: Schedule | None = None,
) -> Charges:
    """THE ONE COST MODEL: every cost of one leg of shares at a price, in pounds at fx. The
    broker's commission, with the regulators' fees on a sale; the spread and the slippage
    assumed for its type (quoted: the line's own quoted half spread and as much again, a line
    without one refused by name); the conversion of the money moved, on a line not in pounds; and
    the UK tax the line states, on a purchase. fees: the broker's schedule, today's when None."""
    if shares <= 0:
        raise ValueError(f"{line.symbol}: {shares} shares {leg.value}; the leg says which side")
    value, fee = shares * price, (FEES if fees is None else fees)[line.venue, line.currency]
    commission = max(fee.minimum, fee.per_share * shares + fee.of_value * value)
    if fee.cap is not None:
        commission = min(commission, fee.cap * value)
    if fee.most is not None:
        commission = min(commission, fee.most)
    if leg is not Leg.BUY:
        commission += fee.sold_value * value + min(fee.sold_share * shares, fee.sold_most)
    venue = max(fee.market * value * fx, fee.market_least) + fee.clearing  #: in pounds
    tax = line.uk_tax * value if leg is Leg.BUY else Decimal(0)
    moved = (
        (value + commission + tax) * fx + venue
        if leg is Leg.BUY
        else (value - commission) * fx - venue
    )
    half, slip = assumed(line)
    if quoted:
        if line.symbol not in QUOTED:
            raise ValueError(f"{line.symbol}: no quoted spread to charge an intraday trade")
        half = slip = QUOTED[line.symbol]  #: the share's own quote: no leverage on top
    slips = slip * (STOP_SLIPS if leg is Leg.STOP else 1)
    return Charges(
        commission * fx + venue,
        half * value * fx,
        slips * value * fx,
        Decimal(0) if line.currency == "GBP" else moved * CONVERSION,
        tax * fx,
    )


def size(
    decision: Decision,
    line: Line,
    price: Decimal,
    fx: Decimal,
    settings: Settings,
    held: Mapping[str, int],
    market: Decimal | None = None,
    traded: Decimal | None = None,
    level: Decimal | None = None,
    bars: Sequence[Bar] | None = None,
    risk: Decimal = RISK,
    full_pounds: Decimal | None = None,
    part: Decimal = Decimal(1),  #: the share of the room the buy may fill
) -> Order:
    """The most whole shares whose cost, with the shares already held, fits the line's room (fx:
    pounds per unit of the line's currency; held: book.positions), and the stop, for a buy. A live
    price (market) puts the stop under it and refuses a buy it would sell at once; traded (pounds
    over TRADED_DAYS) holds the shares to LIQUIDITY of it; a rule's level rests as the stop when
    tighter than the floor (B6). Given the line's daily bars, the stop is 2 ATR(14) under the
    entry and the shares lose at most `risk` of the capital there (his 4 Dec ruling, O236)."""
    if decision.action is not Action.BUY or decision.symbol != line.symbol:
        raise ValueError(f"{line.symbol}: only a buy for this line is sized, not {decision}")
    order_id = order_id_of(decision)
    stop = stop_of(line, price, market, level, order_id, bars)

    base = Order(order_id, line, 1, price, fx, stop, session=decision.day, market=market)
    base = replace(base, full_pounds=full_pounds)
    if market is not None:
        _above_stop(replace(base, stop=stop_of(line, price, None, level, order_id, bars)))

    #: R-RUNNER-535: shares are counted at the dearer of the signal's price and the live one, so a
    #: gap up never makes a holding cost more than its room.
    counted = max(price, market or price)
    space, fees = (room(line, settings) if full_pounds is None else full_pounds), settings.fees
    space *= part
    fits = most(space, counted * fx, lambda n: cost(replace(base, quantity=n, price=counted), fees))
    if fits == 0:
        raise Refused(f"{order_id}: one share costs more than the room of {space} pounds")
    at_risk = None if bars is None else risk_cap(risk, settings, counted - stop, fx)
    liquid = None if traded is None else int(LIQUIDITY * traded / (counted * fx))
    sized = Sizing(space, fits, at_risk, liquid, already := held.get(line.symbol, 0))
    fits = min(cap for cap in (fits, at_risk, liquid, settings.shares) if cap is not None)
    if fits <= already:
        raise Refused(f"{order_id}: {already} shares held leave no room for more")
    bought = replace(base, quantity=fits - already, sized=sized)
    gate(bought, settings, held, traded=traded)
    return bought


def expected_gain(bars: Sequence[Bar], order: Order) -> Decimal:
    """The pounds a trade is expected to gain: the line's mean daily close-to-close move over its
    last TRADED_DAYS bars (no rule forecasts one), on the order's shares, at its rate."""
    last = bars[-TRADED_DAYS - 1 :]
    moves = [abs(b.close - a.close) for a, b in zip(last, last[1:], strict=False)]
    return sum(moves, Decimal(0)) / max(len(moves), 1) * order.quantity * order.fx


def thin(order: Order, gain: Decimal) -> bool:
    """TRD-10: whether the pounds a trade is expected to gain are under twice the pounds its
    round trip costs, every charge of both legs (charges), so it is flagged, not skipped."""
    legs = (charges(order.line, leg, order.quantity, order.price, order.fx) for leg in _TRIP)
    return gain < 2 * sum((c.total for c in legs), Decimal(0))


def gap_loss(order: Order, fill: Decimal) -> Decimal:
    """STP-10: the pounds a stop's sale at `fill` loses against the order's price, charges
    apart. A gap that jumps the stop sells below it, so this is more than the stop's own."""
    return max(Decimal(0), (order.price - fill) * order.quantity * order.fx)


def gapped(order: Order, fill: Decimal, settings: Settings) -> bool:
    """Whether a stop's sale at `fill` lost more than GAP_LOSS of the capital: such a gap is
    held against the limit, and the desk is to stand down (STP-10, SIZ-09: sizing at a fifth
    of the capital over the leverage keeps a market gap of up to 25% inside it)."""
    return gap_loss(order, fill) > GAP_LOSS * settings.capital


def order_id_of(decision: Decision) -> str:
    """The id of the order a decision makes: its day, its strategy and its line."""
    return f"{decision.day:%Y%m%d}-{decision.strategy}-{decision.symbol}"


ZOO = "zoo_"  #: the front of every zoo rule's name (desk/intraday.py): a MACHINERY TEST's
#: THE ZOO'S OWN ALLOWANCE, apart from the desk's (day.standing counts each alone; his 24 Nov ruling
#: in docs/DECISIONS.md): 5,000 pounds, 20 lines, 20 new lines a day.
ZOO_ROOM = Settings(Decimal(5_000), new_lines=20, lines=20)
#: The daily round's: a line's room the whole of it; the zoo's total within it is day._zoo_full's.
ZOO_DAY = replace(ZOO_ROOM, holdings=1)


def is_zoo(order_id: str) -> bool:
    """Whether the order, or the stop it left, is a zoo rule's: its strategy part begins ZOO."""
    return order_id.split("-")[1:2] != [] and order_id.split("-")[1].startswith(ZOO)


_INTRADAY = re.compile(r"^\d{8}-.+-\d{4}[BS](-.+)?$")


def is_intraday(order_id: str) -> bool:
    """Whether the order, or the stop or re-send it left, is an intraday rule's: bar_rounds
    names it day-rule-line-HHMM and the side's first letter."""
    return _INTRADAY.match(order_id) is not None


BUYBACK = "buyback"  #: the strategy name of a short line's buy-back to flat (day._buy_back)
BALANCED_WORD = "balanced"  #: the plain four-asset holding's strategy word (balanced, RB-1008)


def strategy_of(order_id: str) -> str:
    """The strategy whose decision made the order, or the stop it left."""
    parts = order_id.split("-")
    if len(parts) < 3 or not all(parts[:3]):
        raise ValueError(f"order id {order_id!r} is not day-strategy-line; no strategy can be read")
    return parts[1]


def cost(order: Order, fees: Schedule | None = None) -> Decimal:
    """The pounds the order takes at its price: its value, the broker's commission, the UK
    tax, and on a line not in pounds the conversion of them all. The spread and the slippage
    are what its fill loses against that price: they are counted in its profit, not here."""
    paid = charges(order.line, Leg.BUY, order.quantity, order.price, order.fx, fees=fees)
    value = order.quantity * order.price * order.fx
    return value + paid.commission + paid.currency + paid.uk_taxes


def _within_standing(
    order: Order, settings: Settings, held: Mapping[str, int], standing: Standing
) -> None:
    """Refuses a buy past a loss limit, the day's new lines, the fall from the book's high, or
    while the restart rule still refuses after a fall stopped buying (risk.Restart)."""
    _within_limits(order, settings, held, standing)
    fallen = fall_limit(standing, settings.capital, settings.peak_fall)
    if fallen is not None:
        raise Refused(f"{order.order_id}: no buy past {fallen}")
    if standing.restart is not None and (why := restart_refused(standing.restart)):
        raise Refused(f"{order.order_id}: no buy, {why}")


def _calm(order: Order, moves: Mapping[str, tuple[float, ...]]) -> None:
    """Refuses a buy of a five-times line whose market (its last twenty returns over its
    leverage) swings too much, or has under twenty returns to judge it by."""
    line = order.line
    market = tuple(r / line.leverage for r in moves.get(line.symbol, ())[-SWING_DAYS:])
    if line.leverage >= 5 and len(market) < SWING_DAYS:
        raise Refused(
            f"{order.order_id}: {line.symbol} has {len(market)} daily moves, "
            f"under {SWING_DAYS}: its swing cannot be judged"
        )
    if why := five_times_refusal(Decimal(line.leverage), market):
        raise Refused(f"{order.order_id}: {why}")


#: His 22 Dec ruling on five-times funds: at most 5% of the pot in all of them together.
ALL_FIVE_TIMES_SHARE = Decimal("0.05")


def _within_five_times(order: Order, settings: Settings, five_times: Decimal | None) -> None:
    """Refuses a buy of a five-times line that takes the pounds the book's five-times holdings
    cost past ALL_FIVE_TIMES_SHARE of the capital; None, or a lesser line, checks nothing."""
    if five_times is None or order.line.leverage < FIVE_TIMES:
        return
    if (total := five_times + cost(order, settings.fees)) > ALL_FIVE_TIMES_SHARE * settings.capital:
        raise Refused(
            f"{order.order_id}: five-times lines would hold {total} pounds, over "
            f"{ALL_FIVE_TIMES_SHARE:.0%} of the capital of {settings.capital}"
        )


def _room_named(order: Order | Sale, settings: Settings, limit: Decimal) -> str:
    """The room a buy is over, named: the holding's own free cash (full_pounds), else the line's
    fifth, or 2 in 100 of the capital for a five-times line."""
    if isinstance(order, Order) and order.full_pounds is not None:
        return f"the holding's free cash of {limit}"
    share = "2%" if order.line.leverage >= FIVE_TIMES else "a fifth"
    return f"{share} of the capital of {settings.capital}"


def gate(
    order: Order | Sale,
    settings: Settings,
    held: Mapping[str, int],
    standing: Standing | None = None,
    exposure: Exposure | None = None,
    moves: Mapping[str, tuple[float, ...]] | None = None,
    traded: Decimal | None = None,
    at_risk: AtRisk | None = None,
    fills: tuple[Fill, ...] | None = None,
    price_age: timedelta | None = None,
    bar: timedelta | None = None,
    five_times: Decimal | None = None,
) -> str | None:
    """The one pre-trade gate, on the send path: raises Refused, or lets the order through,
    words back when its price was stale (_stale): a buy on one refused, a sale told. None checks
    nothing. held is the book (book.positions): a sale, or a buy-back of a short, meets its shares
    alone (_shares); a new line needs a holding free, shares held and ordered counted at the
    order's price and rate. A buy is refused: bought BUYS_PER_LINE_PER_DAY times in the
    day's fills; past a loss limit or the day's new lines (standing, risk.Standing); taking its
    underlying over its share of the capital (exposure); moving with a held line above the
    settings' correlation, or a five-times line swinging 15% a year (moves, _calm); above
    LIQUIDITY of the pounds its line traded (SIZ-10); past the open-risk cap (at_risk)."""
    symbol = order.line.symbol
    if _shares(order, held) or isinstance(order, Sale):
        return _stale(order, price_age, bar)
    _priced(order, price_age, bar)
    if fills is not None:
        _bought_often(order, fills)
    if standing is not None:
        _within_standing(order, settings, held, standing)
    if exposure is not None:
        _within_underlying(order, settings, exposure)
    if moves is not None:
        _apart(order, settings, held, moves)
        _calm(order, moves)
    if symbol not in held and len(held) >= settings.lines:
        raise Refused(f"{order.order_id}: {len(held)} holdings already, at most {settings.lines}")
    whole = replace(order, quantity=order.quantity + held.get(symbol, 0))
    _liquid(whole, traded, order, settings, five_times)
    limit = room(order.line, settings) if order.full_pounds is None else order.full_pounds
    if (pounds := cost(whole, settings.fees)) > limit:
        why = _room_named(order, settings, limit)
        raise Refused(
            f"{order.order_id}: {pounds} pounds for {whole.quantity} shares, counted "
            f"{order.line.leverage} times for what it controls, is over {why}"
        )
    _within_open_risk(order, settings, at_risk)
    return None


def _stale(order: Order | Sale, age: timedelta | None, bar: timedelta | None) -> str | None:
    """Words for a price older than STALE_BARS bars of its line, else None; no age or no bar
    tells nothing (RB-888)."""
    if age is None or bar is None or age <= STALE_BARS * bar:
        return None
    return (
        f"{order.order_id}: the price of {order.line.symbol} is {age.total_seconds() / 60:g} min "
        f"old, over {STALE_BARS} bars of {bar.total_seconds() / 60:g} min"
    )


def _priced(order: Order, age: timedelta | None, bar: timedelta | None) -> None:
    """Refuses a buy whose price is stale, at or under its stop, or far from the market."""
    if stale := _stale(order, age, bar):
        raise Refused(stale)
    _above_stop(order)
    _near_market(order)


def _bought_often(order: Order, fills: tuple[Fill, ...]) -> None:
    """Refuses a buy of a line the day's fills show bought BUYS_PER_LINE_PER_DAY times already."""
    symbol = order.line.symbol
    bought = {f.order_id for f in fills if f.symbol == symbol and f.quantity > 0}
    if len(bought) >= BUYS_PER_LINE_PER_DAY and order.order_id not in bought:
        raise Refused(
            f"{order.order_id}: {symbol} bought {len(bought)} times today, "
            f"at most {BUYS_PER_LINE_PER_DAY} buys a line a day"
        )


def _shares(order: Order | Sale, held: Mapping[str, int]) -> bool:
    """Whether the order meets its line's shares alone, refused if they do not allow it: a sale
    needs them in the book, the desk long only; a buy on a line held below none (a short, given by
    book.send) is refused but its buy-back's (day._buy_back), to flat exactly and never past it, as
    a sale meets no limit. True: a buy-back, which meets nothing more."""
    symbol, has = order.line.symbol, held.get(order.line.symbol, 0)
    if isinstance(order, Sale) and order.quantity > has:
        raise Refused(
            f"{order.order_id}: sells {order.quantity} of {symbol}, the book holds "
            f"{has}: the desk is long only"
        )
    back = has < 0 and order.quantity == -has and strategy_of(order.order_id) == BUYBACK
    if isinstance(order, Order) and has < 0 and not back:
        raise Refused(
            f"{order.order_id}: buys {order.quantity} of {symbol}, the book {has}: a line found "
            "short is bought back to flat by its buy-back alone, never past it"
        )
    return isinstance(order, Order) and has < 0


def _within_open_risk(order: Order, settings: Settings, at_risk: AtRisk | None) -> None:
    """Refuses a buy whose own pounds at risk, quantity x (price - stop), take the book's past
    settings.open_risk of the capital; None checks nothing. Stops and sales never come here."""
    added = order.quantity * (order.price - order.stop) * order.fx
    if at_risk is not None and (
        over := open_risk_limit(at_risk, added, settings.capital, settings.open_risk)
    ):
        raise Refused(f"{order.order_id}: no buy past {over}")


def _liquid(
    whole: Order, traded: Decimal | None, order: Order, settings: Settings, five: Decimal | None
) -> None:
    """Refuses shares worth over LIQUIDITY of the pounds the line traded, or a five-times buy
    past 5% of the capital with the pounds five already held; None checks nothing."""
    _within_five_times(order, settings, five)
    if traded is not None and whole.quantity * whole.price * whole.fx > LIQUIDITY * traded:
        raise Refused(
            f"{whole.order_id}: {whole.quantity} shares are over {LIQUIDITY:.0%} of the "
            f"{traded} pounds {whole.line.symbol} traded in {TRADED_DAYS} days"
        )


def _near_market(order: Order) -> None:
    """Refuses a buy sized on a price more than a tenth of itself above the line's latest broker
    price (a stale or wrong signal price); a live price above the sized one is counted by size."""
    if order.market is not None and order.price - order.market > order.price / 10:
        raise Refused(
            f"{order.order_id}: {order.line.symbol} sized on {order.price} but the broker's "
            f"latest is {order.market:.1f}, more than a tenth apart"
        )


def _above_stop(order: Order) -> None:
    """Refuses a buy whose live price is at or under its stop: it would be sold at once."""
    if order.market is not None and order.market <= order.stop:
        raise Refused(
            f"{order.order_id}: the emergency rule: {order.line.symbol} trades at {order.market}, "
            f"at or under the stop of {order.stop}; bought, it would be sold at once"
        )
