"""orders - AN ORDER, SIZED FROM THE ONE CAPITAL NUMBER. It cannot exist without its stop,
and the one pre-trade gate reads the same capital number as the sizer. THE ONE COST MODEL:
every cost of a leg, line by line, for whoever prices a buy, a sale or a stop's sale. AND THE
ONE ROUNDING POLICY for what is published of it."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal
from enum import Enum
from operator import attrgetter
from typing import Protocol

from desk.lines import Line
from desk.orders_parts import (
    BROKER as BROKER,
)
from desk.orders_parts import (
    CONVERSION as CONVERSION,
)
from desk.orders_parts import (
    FEES as FEES,
)
from desk.orders_parts import (
    HALF_SPREAD as HALF_SPREAD,
)
from desk.orders_parts import (
    SLIPPAGE as SLIPPAGE,
)
from desk.orders_parts import (
    STOP_SLIPS as STOP_SLIPS,
)
from desk.orders_parts2 import Refused as Refused
from desk.orders_parts2 import _apart, _within_limits, _within_underlying, daily_moves
from desk.risk import Exposure, Standing, fall_limit, open_risk_limit
from desk.store import Bar
from desk.strategy import Action, Decision

moves = daily_moves  #: the daily returns the correlation gate reads (orders_parts2)

#: His ruling of 13 November 2026 (docs/DECISIONS.md): at most five holdings, each a fifth of
#: the capital counted at what the line controls, and a stop where its market has fallen 10%.
HOLDINGS = 5
STOP_FALL = Decimal("0.10")
ZOO_ATRS, ZOO_WINDOW = 2, 14  #: the zoo's stop: this many ATRs of this many bars under the price
#: His 4 Dec ruling (O236): a buy sized from bars rests its stop 2 ATR(14) under the entry and
#: risks this share of the capital (the zoo's one share needs no such share).
RISK = Decimal("0.005")
#: STP-10, the one home (R-RUNGS-11, docs/DECISIONS.md): the most of the capital one holding may
#: lose when a gap jumps its stop; the stop alone risks STOP_FALL / HOLDINGS of it (2%).
GAP_LOSS = Decimal("0.05")
#: SIZ-10, the one home (R-MONEY, docs/DECISIONS.md): no position above this share of its line's
#: traded value over the last TRADED_DAYS sessions, so the desk never is the market.
LIQUIDITY = Decimal("0.01")
TRADED_DAYS = 20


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
    lines: int = HOLDINGS  #: the most lines held at once: the desk's five, the zoo's own twenty

    def __post_init__(self) -> None:
        if not self.capital.is_finite() or self.capital <= 0:
            raise ValueError(f"a capital of {self.capital} pounds")
        if not 0 < self.peak_fall <= 1:
            raise ValueError(f"a fall limit of {self.peak_fall}")
        if self.correlation <= 0:
            raise ValueError(f"a correlation cap of {self.correlation}")
        if not (0 < self.day_loss <= self.week_loss <= 1) or min(self.new_lines, self.lines) < 1:
            raise ValueError(f"limits of {self.day_loss}, {self.week_loss} and {self.new_lines}")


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

    def __post_init__(self) -> None:
        if self.quantity <= 0 or not 0 < self.stop < self.price:
            raise ValueError(f"order {self.order_id}: needs shares, and a stop below its price")
        if self.fx <= 0 or (self.line.currency == "GBP" and self.fx != 1):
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

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError(f"sale {self.order_id}: needs shares to sell")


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


def charges(line: Line, leg: Leg, shares: int, price: Decimal, fx: Decimal) -> Charges:
    """THE ONE COST MODEL: every cost of one leg of shares at a price, in pounds at fx. The
    broker's commission, with the regulators' fees on a sale; the spread and the slippage
    assumed; the conversion of the money moved, on a line not in pounds; and the UK tax the
    line states, on a purchase."""
    if shares <= 0:
        raise ValueError(f"{line.symbol}: {shares} shares {leg.value}; the leg says which side")
    value, fee = shares * price, FEES[line.venue, line.currency]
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
    slips = SLIPPAGE * (STOP_SLIPS if leg is Leg.STOP else 1)
    return Charges(
        commission * fx + venue,
        HALF_SPREAD * line.leverage * value * fx,
        slips * line.leverage * value * fx,
        Decimal(0) if line.currency == "GBP" else moved * CONVERSION,
        tax * fx,
    )


def stop_under(line: Line, price: Decimal) -> Decimal:
    """THE STOP FOR A PRICE: where the line's market has fallen 10% from it. Sizing asks it at
    the signal close; the stop a fill is to rest at is asked at the fill's price, so a gap
    down puts it under the fill, never above it, and a gap up keeps it 10% under its own."""
    if STOP_FALL * line.leverage >= 1:
        raise ValueError(f"{line.symbol}: at {line.leverage} times, a 10% fall empties the line")
    return price * (1 - STOP_FALL * line.leverage)


class Ranged(Protocol):
    """A bar of any span (a daily Bar, a five-minute Candle): the range the ATR reads."""

    @property
    def high(self) -> Decimal:
        """The bar's high."""
        ...

    @property
    def low(self) -> Decimal:
        """The bar's low."""
        ...

    @property
    def close(self) -> Decimal:
        """The bar's close."""
        ...


def atr(line: Line, bars: Sequence[Ranged], window: int) -> Decimal:
    """THE DESK'S ONE ATR: the mean of the last `window` true ranges of a line's daily bars (each
    the high less the low, widened to the prior close on a gap). Every stop reads it; a line short
    of window + 1 bars is refused by name."""
    if len(bars) <= window:
        raise ValueError(f"{line.symbol}: {len(bars)} bars, an ATR({window}) needs {window + 1}")
    last = bars[-window - 1 :]
    ranges = (
        max(b.high, a.close) - min(b.low, a.close) for a, b in zip(last, last[1:], strict=False)
    )
    return sum(ranges, Decimal(0)) / window


def zoo_level(line: Line, price: Decimal, bars: Sequence[Ranged]) -> Decimal:
    """THE ZOO RULE'S STOP (money-zoo-stops, his 3 Dec): a rule declaring none rests 2 ATR(14) of
    its bars under the price, never under the 10% stop_under floor; a line short of 15 bars, or
    whose ATR puts the level at the price or above, keeps it. The zoo's path alone calls it."""
    floor = stop_under(line, price)
    if len(bars) <= ZOO_WINDOW:
        return floor
    level = price - ZOO_ATRS * atr(line, bars, ZOO_WINDOW)
    return level if floor < level < price else floor


def _most(room: Decimal, one: Decimal, paid: Callable[[int], Decimal]) -> int:
    """The most whole shares whose cost (paid) fits the room, 0 if one does not; one is the
    pounds of a share, which bounds the search."""
    fits, over = 0, int(room / one) + 2
    while over - fits > 1:  #: cost grows with the shares, so halve the gap until it closes
        middle = (fits + over) // 2
        fits, over = (middle, over) if paid(middle) <= room else (fits, middle)
    return fits


def _stop_of(
    line: Line,
    price: Decimal,
    market: Decimal | None,
    level: Decimal | None,
    name: str,
    bars: Sequence[Bar] | None,
) -> Decimal:
    """The stop a buy rests at: 2 ATR(14) of the line's own bars under the lower of the prices (the
    10% one where no bars are given), or a rule's level when that is tighter; a level not between
    0 and the price is refused, as is an ATR leaving the stop at or over the entry or under 0."""
    entry = min(price, market or price)
    if bars is not None and len(bars) <= ZOO_WINDOW:
        raise Refused(f"{name}: {len(bars)} bars, an ATR({ZOO_WINDOW}) needs {ZOO_WINDOW + 1}")
    stop = (
        stop_under(line, entry) if bars is None else entry - ZOO_ATRS * atr(line, bars, ZOO_WINDOW)
    )
    if not 0 < stop < entry:
        raise Refused(
            f"{name}: a stop of {stop} under {entry}: the ATR is nil or wider than the price"
        )
    if level is None:
        return stop
    if not 0 < level < price:
        raise ValueError(f"{name}: a stop level of {level} is not between 0 and the price {price}")
    return max(stop, level)


def _risk_cap(risk: Decimal, settings: Settings, loss: Decimal, fx: Decimal) -> int:
    """The most whole shares that lose `risk` of the capital at `loss` a share (line currency)."""
    return int(risk * settings.capital / (loss * fx))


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
    stop = _stop_of(line, price, market, level, order_id, bars)

    def order(quantity: int) -> Order:
        return Order(order_id, line, quantity, price, fx, stop, session=decision.day, market=market)

    if market is not None:
        _above_stop(replace(order(1), stop=_stop_of(line, price, None, level, order_id, bars)))

    #: R-RUNNER-535: shares are counted at the dearer of the signal's price and the live one, so a
    #: gap up never makes a holding cost more than its room.
    counted = max(price, market or price)

    room = _room(line, settings)
    fits = _most(room, counted * fx, lambda quantity: cost(replace(order(quantity), price=counted)))
    if fits == 0:
        raise Refused(f"{order_id}: one share costs more than the room of {room} pounds")
    if bars is not None:
        fits = min(fits, _risk_cap(risk, settings, counted - stop, fx))
    already = held.get(line.symbol, 0)
    if traded is not None:
        fits = min(fits, int(LIQUIDITY * traded / (counted * fx)))
    if fits <= already:
        raise Refused(f"{order_id}: {already} shares held leave no room for more")
    bought = order(fits - already)
    gate(bought, settings, held, traded=traded)
    return bought


def traded_value(bars: Sequence[Bar], fx: Decimal) -> Decimal:
    """The pounds a line traded over its last TRADED_DAYS bars, each at its close, at fx."""
    return sum((b.close * b.volume for b in bars[-TRADED_DAYS:]), Decimal(0)) * fx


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


def strategy_of(order_id: str) -> str:
    """The strategy whose decision made the order, or the stop it left."""
    parts = order_id.split("-")
    if len(parts) < 3 or not all(parts[:3]):
        raise ValueError(f"order id {order_id!r} is not day-strategy-line; no strategy can be read")
    return parts[1]


def cost(order: Order) -> Decimal:
    """The pounds the order takes at its price: its value, the broker's commission, the UK
    tax, and on a line not in pounds the conversion of them all. The spread and the slippage
    are what its fill loses against that price: they are counted in its profit, not here."""
    paid = charges(order.line, Leg.BUY, order.quantity, order.price, order.fx)
    value = order.quantity * order.price * order.fx
    return value + paid.commission + paid.currency + paid.uk_taxes


def _within_standing(
    order: Order, settings: Settings, held: Mapping[str, int], standing: Standing
) -> None:
    """Refuses a buy past a loss limit, the day's new lines, or the fall from the book's high."""
    _within_limits(order, settings, held, standing)
    fallen = fall_limit(standing, settings.capital, settings.peak_fall)
    if fallen is not None:
        raise Refused(f"{order.order_id}: no buy past {fallen}")


def gate(
    order: Order | Sale,
    settings: Settings,
    held: Mapping[str, int],
    standing: Standing | None = None,
    exposure: Exposure | None = None,
    moves: Mapping[str, tuple[float, ...]] | None = None,
    traded: Decimal | None = None,
    at_risk: Mapping[str, Decimal] | None = None,
) -> None:
    """The one pre-trade gate, on the send path: raises Refused, or lets the order through.
    held is the book (book.positions): a sale, or a buy-back of a line held short, meets its
    shares alone (_shares); a new line needs one of the five holdings free, and a line's shares,
    held and ordered, are counted together at the order's price and rate. Given the book's standing
    (risk.Standing), a buy is refused once a loss limit is reached, and a new line once the
    day's new lines are used up; None checks neither (the send path does not yet give it). Given
    the pounds the book controls per underlying (exposure), a buy is refused that would take
    its underlying market over its share of the capital; None checks nothing. Given the daily
    returns of the order's line and of the lines held, over the same days (moves, by symbol), a
    buy is refused that moves with a held line above the settings' correlation; None checks
    nothing, as does a line with no returns. Given the pounds the line traded (traded_value), a
    buy is refused that takes shares, held and ordered, above LIQUIDITY of them (SIZ-10). Given the
    pounds at risk of each line held (at_risk), one past the open-risk cap (_within_open_risk)."""
    symbol = order.line.symbol
    if _shares(order, held) or isinstance(order, Sale):
        return
    _above_stop(order)
    if standing is not None:
        _within_standing(order, settings, held, standing)
    if exposure is not None:
        _within_underlying(order, settings, exposure)
    if moves is not None:
        _apart(order, settings, held, moves)
    if symbol not in held and len(held) >= settings.lines:
        raise Refused(f"{order.order_id}: {len(held)} holdings already, at most {settings.lines}")
    whole = replace(order, quantity=order.quantity + held.get(symbol, 0))
    _liquid(whole, traded)
    if cost(whole) > _room(order.line, settings):
        raise Refused(
            f"{order.order_id}: {cost(whole)} pounds for {whole.quantity} shares, counted "
            f"{order.line.leverage} times for what it controls, is over a fifth of the "
            f"capital of {settings.capital}"
        )
    _within_open_risk(order, settings, at_risk)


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
    back = has < 0 and order.quantity == -has and strategy_of(order.order_id) == "buyback"
    if isinstance(order, Order) and has < 0 and not back:
        raise Refused(
            f"{order.order_id}: buys {order.quantity} of {symbol}, the book {has}: a line found "
            "short is bought back to flat by its buy-back alone, never past it"
        )
    return isinstance(order, Order) and has < 0


def _within_open_risk(
    order: Order, settings: Settings, at_risk: Mapping[str, Decimal] | None
) -> None:
    """Refuses a buy whose own pounds at risk, quantity x (price - stop), take the book's past
    settings.open_risk of the capital; None checks nothing. Stops and sales never come here."""
    added = order.quantity * (order.price - order.stop) * order.fx
    if at_risk is not None and (
        over := open_risk_limit(at_risk, added, settings.capital, settings.open_risk)
    ):
        raise Refused(f"{order.order_id}: no buy past {over}")


def _liquid(whole: Order, traded: Decimal | None) -> None:
    """Refuses shares worth over LIQUIDITY of the pounds the line traded; None checks nothing."""
    if traded is not None and whole.quantity * whole.price * whole.fx > LIQUIDITY * traded:
        raise Refused(
            f"{whole.order_id}: {whole.quantity} shares are over {LIQUIDITY:.0%} of the "
            f"{traded} pounds {whole.line.symbol} traded in {TRADED_DAYS} days"
        )


def _above_stop(order: Order) -> None:
    """Refuses a buy whose live price is at or under its stop: it would be sold at once."""
    if order.market is not None and order.market <= order.stop:
        raise Refused(
            f"{order.order_id}: the emergency rule: {order.line.symbol} trades at {order.market}, "
            f"at or under the stop of {order.stop}; bought, it would be sold at once"
        )


def _room(line: Line, settings: Settings) -> Decimal:
    """Pounds one holding in the line may cost: a fifth of the capital, counted at what the
    line controls."""
    return settings.capital / settings.holdings / line.leverage
