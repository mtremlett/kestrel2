"""risk - WHERE THE BOOK STANDS AGAINST ITS LOSS AND ORDER-RATE LIMITS (canon B1). The book's
standing is data in: the pounds lost today and this week, and the new lines entered today. The
limits are numbers in desk.orders.Settings, beside the capital; this module owns none of them.
The pre-trade gate refuses a new entry past either, and the paper desk alerts on a loss limit."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # broker imports this module; the type is only named
    from desk.broker import Fill


@dataclass(frozen=True)
class Standing:
    """The book's losses so far, in pounds (0 when it is up), and the new lines it entered today."""

    day_loss: Decimal  #: the last published session's loss
    week_loss: Decimal  #: since the week's open
    new_lines: int
    fall: Decimal = Decimal(0)  #: pounds the book stands below its highest point (0 at it)
    restart: Restart | None = None  #: once a fall stopped buying, the restart rule's record
    resumed: Resumed | None = None  #: once buying began again after a fall, since when
    sale_fall: Decimal | None = None  #: while his release is unread, what the sale is asked on

    def __post_init__(self) -> None:
        if min(self.day_loss, self.week_loss, self.fall) < 0 or self.new_lines < 0:
            raise ValueError(f"a standing of {self}: losses and new lines are never below nothing")


@dataclass(frozen=True)
class Restart:
    """What the restart rule reads once a fall stopped buying: the trading days since, the
    S&P 500's last close and its 200-day average, whether the cause is written down, the days
    of the big falls it is handed, and the day he signed, if he did."""

    days_since_sale: int
    index_close: Decimal
    index_average: Decimal
    cause_written: bool
    falls: tuple[date, ...] = ()
    signed: date | None = None

    def __post_init__(self) -> None:
        if self.days_since_sale < 0:
            raise ValueError(f"a restart of {self}: the days since the fall are never below 0")


@dataclass(frozen=True)
class Resumed:
    """What the half-size rule (restart_size) reads once buying began again after a fall: the
    trading days since, and the pot's worth in pounds now and on the day it began again."""

    days_since_restart: int
    worth: Decimal
    restarted_at: Decimal


@dataclass(frozen=True)
class Unrated:
    """An underlying market holding a line whose currency has no rate in pounds today: its
    pounds cannot be counted, and are never guessed with a default rate."""

    currency: str


#: the pounds the book controls per underlying market, or why they cannot be counted today
Exposure = Mapping[str, Decimal | Unrated]
#: the pounds at risk of each line held, to its stop, or why they cannot be counted today
AtRisk = Mapping[str, Decimal | Unrated]


def loss_limit(standing: Standing, capital: Decimal, day: Decimal, week: Decimal) -> str | None:
    """Which loss limit the book has reached (its loss at or past that share of the capital),
    in words, or None while it is under both."""
    for name, lost, share, when in (
        ("day", standing.day_loss, day, "in the last session"),
        ("week", standing.week_loss, week, "this week"),
    ):
        if lost >= capital * share:
            return (
                f"the {name}-loss limit: {lost} pounds lost {when}, the limit "
                f"{share:.0%} of the capital of {capital} ({capital * share} pounds)"
            )
    return None


def fall_limit(standing: Standing, capital: Decimal, share: Decimal) -> str | None:
    """Whether the book stands at or past its share of the capital below its highest point
    (AG-05), in words, or None while it is nearer the high."""
    if standing.fall >= capital * share:
        return (
            f"the fall limit: {standing.fall} pounds below the book's highest, the limit "
            f"{share:.0%} of the capital of {capital} ({capital * share} pounds)"
        )
    return None


#: the share of the capital below its highest point at which the whole paper book is sold
#: (his 22 Dec: a 25% worst fall)
SALE_FALL = Decimal("0.25")


def sale_due(standing: Standing, capital: Decimal) -> str | None:
    """Whether the book has fallen a quarter of its capital below its highest point, so that
    every holding is to be sold, in words, or None while it is nearer the high."""
    other = getattr(standing, "sale_fall", None)
    fall = standing.fall if other is None else other
    if fall >= capital * SALE_FALL:
        return (
            f"the whole-book sale: {fall} pounds below the book's highest, "
            f"{SALE_FALL:.0%} of the capital of {capital} ({capital * SALE_FALL} pounds)"
        )
    return None


#: trading days buying stays off after a whole-book sale (his 22 Dec ruling)
RESTART_WAIT_DAYS = 20


def _unsigned_second_fall(falls: tuple[date, ...], signed: date | None) -> str | None:
    """The condition only his signature lifts: the last two falls are under twelve months
    apart and he has not signed on or after the later one."""
    last = sorted(falls)[-2:]
    if len(last) < 2:
        return None
    earlier, later = last
    a_year_apart = (later.year, later.month, later.day) >= (
        earlier.year + 1,
        earlier.month,
        earlier.day,
    )
    if a_year_apart or (signed is not None and signed >= later):
        return None
    return (
        f"the big falls of {earlier} and {later} are under twelve months apart and "
        f"his signature on or after {later} is wanting"
    )


def restart_refused(restart: Restart) -> str | None:
    """Why buying may not restart after a whole-book sale, in words naming every condition
    not met, or None when twenty trading days passed, the S&P 500 closed above its 200-day
    average, the cause of the fall is written down and, after a second big fall inside twelve
    months, he has signed."""
    unmet = []
    days = restart.days_since_sale
    if days < RESTART_WAIT_DAYS:
        unmet.append(f"only {days} of {RESTART_WAIT_DAYS} trading days have passed")
    if (close := restart.index_close) <= restart.index_average:
        unmet.append(f"the S&P 500 close {close} is not above its 200-day average")
    if not restart.cause_written:
        unmet.append("the cause of the fall is not written down")
    if unsigned := _unsigned_second_fall(restart.falls, restart.signed):
        unmet.append(unsigned)
    return "restart refused: " + "; ".join(unmet) if unmet else None


#: trading days buying stays at half size after it restarts (his 22 Dec ruling)
FULL_SIZE_WAIT_DAYS = 60


def restart_size(*, days_since_restart: int, worth: Decimal, restarted_at: Decimal) -> Decimal:
    """The share of its usual room a line may fill once buying restarted after a big fall: half,
    and the whole only when sixty trading days have passed and the pot is worth more than
    when buying began again."""
    if days_since_restart < 0:
        raise ValueError(
            f"the days since buying began again are never below 0: {days_since_restart}"
        )
    full = days_since_restart >= FULL_SIZE_WAIT_DAYS and worth > restarted_at
    return Decimal(1) if full else Decimal("0.5")


ORDERS_PER_MINUTE = 10


def next_send_moment(sent: tuple[datetime, ...], now: datetime) -> datetime:
    """When the next order, cancel or stop move may go, from the moments every kind was sent: now
    while fewer than ORDERS_PER_MINUTE went in the last minute, else the moment the oldest of
    those leaves it. Holds and sends nothing, and never touches the kill switch."""
    recent = sorted(t for t in sent if now - timedelta(minutes=1) < t <= now)
    if len(recent) < ORDERS_PER_MINUTE:
        return now
    return recent[-ORDERS_PER_MINUTE] + timedelta(minutes=1)


BUYS_PER_LINE_PER_DAY = 3


def lines_bought_too_often(fills: tuple[Fill, ...]) -> tuple[str, ...]:
    """The lines one day's filled buys bought more than BUYS_PER_LINE_PER_DAY times, sorted.
    A buy is an order: its partial fills count once. A sale is no buy and takes none back."""
    orders: dict[str, set[str]] = {}
    for f in fills:
        if f.quantity > 0:
            orders.setdefault(f.symbol, set()).add(f.order_id)
    return tuple(sorted(s for s, ids in orders.items() if len(ids) > BUYS_PER_LINE_PER_DAY))


def event_limit(events: tuple[str, ...]) -> str | None:
    """Which known market events fall on the day (venues.events names them), in words: the
    desk enters nothing new into one (Q8). None on a plain day."""
    if events:
        return f"the event limit: no new entry on a day of {' and '.join(events)}"
    return None


def underlying_limit(
    exposure: Exposure, underlying: str, added: Decimal, capital: Decimal, cap: Decimal
) -> str | None:
    """Whether a buy would take one underlying market over its share of the capital, in words,
    or None. exposure is the pounds the book controls per underlying (a 3x line counts three
    times its value); added is the buy's own, at its leverage. A market whose pounds cannot be
    counted today (Unrated) refuses the buy, saying so."""
    held = exposure.get(underlying, Decimal(0))
    if isinstance(held, Unrated):
        return (
            f"{underlying} exposure cannot be counted: a line held in it has no rate in pounds "
            f"for {held.currency} today"
        )
    total = held + added
    if total > capital * cap:
        return (
            f"{total} pounds of {underlying} exposure, over {cap:.0%} of the capital of "
            f"{capital} ({capital * cap} pounds)"
        )
    return None


def open_risk_limit(held: AtRisk, added: Decimal, capital: Decimal, cap: Decimal) -> str | None:
    """Whether a new entry would take the book's open risk past its share of the capital, in
    words, or None. held is the pounds at risk per position (shares x (price - resting stop));
    added is the entry's own. A stop above its price counts nothing, never room; a position
    whose pounds cannot be counted (Unrated) refuses the entry, saying so.
    Stops and sales add no risk and never come here."""
    if unrated := [f"{s} ({r.currency})" for s, r in held.items() if isinstance(r, Unrated)]:
        return f"open risk that cannot be counted, no rate in pounds for {', '.join(unrated)}"
    counted = (max(r, Decimal(0)) for r in held.values() if not isinstance(r, Unrated))
    total = sum(counted, Decimal(0)) + max(added, Decimal(0))
    if total > capital * cap:
        return (
            f"{total} pounds of open risk, over {cap:.0%} of "
            f"the capital of {capital} ({capital * cap} pounds)"
        )
    return None


def _mean(xs: tuple[float, ...]) -> float:
    return sum(xs) / len(xs)


def volatility(returns: tuple[float, ...]) -> Decimal:
    """The standard deviation of a line's daily returns (needs two or more days)."""
    if len(returns) < 2:
        raise ValueError(f"volatility needs two or more daily returns, got {len(returns)}")
    mean = _mean(returns)
    return Decimal(str((sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)) ** 0.5))


FIVE_TIMES_SWING_LIMIT = Decimal("0.15")
SWING_DAYS = 20
TRADING_DAYS_A_YEAR = 252


def five_times_refusal(leverage: Decimal, returns: tuple[float, ...]) -> str | None:
    """Why a buy of a five-times line is refused, in words, or None: its market's last twenty
    daily returns swing 15% a year or more (his 22 Dec ruling). Other leverage is not asked.
    Fewer than twenty returns cannot tell the swing and raise, never pass."""
    if leverage < 5:
        return None
    if len(returns) != SWING_DAYS:
        raise ValueError(f"the swing needs {SWING_DAYS} daily returns, got {len(returns)}")
    if any(r != r for r in returns):  # a not-a-number is the only float unequal to itself
        return "the five-times limit: its market's recent moves hold a not a number"
    swing = volatility(returns) * Decimal(TRADING_DAYS_A_YEAR).sqrt()
    if swing >= FIVE_TIMES_SWING_LIMIT:
        return (
            f"the five-times limit: its market swings {swing:.0%} a year over "
            f"{SWING_DAYS} days, at or over {FIVE_TIMES_SWING_LIMIT:.0%}"
        )
    return None


def correlation(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    """Pearson correlation of two lines' daily returns over the same days; a flat line has none."""
    if len(a) != len(b) or len(a) < 2:
        raise ValueError(
            f"correlation needs equal runs of two or more days, got {len(a)}, {len(b)}"
        )
    ma, mb = _mean(a), _mean(b)
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b, strict=True))
    spread = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    if spread == 0:
        raise ValueError("a line whose returns never move has no correlation")
    return float(cov / spread)


def correlated_with(
    returns: tuple[float, ...], held: dict[str, tuple[float, ...]], cap: float
) -> str | None:
    """Which held line the candidate moves with above the cap, in words, or None. The cap is a
    correlation between -1 and 1; a candidate correlated past it is not entered beside that line."""
    for symbol, other in held.items():
        rho = correlation(returns, other)
        if rho > cap:
            return f"correlated {rho:.2f} with held {symbol}, above the cap of {cap:.2f}"
    return None


def shares_for_risk(risk: Decimal, price: Decimal, daily_vol: Decimal) -> int:
    """Shares whose one-day typical move (price x volatility) is the pounds of risk allowed:
    a more volatile line gets the smaller size."""
    if risk <= 0 or price <= 0 or daily_vol <= 0:
        raise ValueError(
            f"sizing needs positive risk, price and volatility: {risk}, {price}, {daily_vol}"
        )
    return int(risk / (price * daily_vol))
