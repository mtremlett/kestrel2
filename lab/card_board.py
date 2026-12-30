"""card_board - A CARD'S ROW ON THE BOARD: ITS OWN FUNDS, YEARS, PRICES AND FILL.

A row is judged on a grid of its own, not the ten kinds the board judges old rules on: SPY first,
the market every rung reads; then the row's other funds; cash last. Its gains hold dividends
always; its signals read the prices its row names, every bar of its funds from their first; it
trades at the price its card names, or not at all. Before SHY began cash earns the US short rate.
A reference series (the VIX, a currency) may decide and is never held; a plain inverse fund may be
held by a row that says it is our variant.

`gate` and `read` are why a row is refused: a card no second reader has confirmed is NOT CONFIRMED,
one whose series are not held for its years WAITS DATA, each with what is missing."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
from numpy.typing import NDArray

from desk import carry, venues
from desk.lines import DOLLARS, POLLED_LINES, POUND, TAG, Line
from desk.store import Bar
from lab import card_freeze, card_rows, judge_strategies, universe
from lab.bills import RATE_LINE
from lab.card_dates import Window
from lab.card_rows import Row
from lab.judge_book import FULL, How

Door = Callable[[Line], Sequence[Bar]]
Grid = NDArray[np.int64]
Series = dict[str, Sequence[Bar]]  #: a fund -> its bars, oldest first
MARKET, CASH = "SPY", "SHY"
WAITS, UNCONFIRMED, UNFROZEN = "WAITS DATA, ", "NOT CONFIRMED, ", "NOT FROZEN, "
TRADED_AT = {
    "same_close": "that close",
    "next_open": "the next open",
    "next_close": "the next close",
}
INVERSE = "inverse fund"  #: the words the variant of a row that holds one must say
#: A fund whose page cannot be read is left off.
PAYS_NOTHING: dict[str, tuple[str, date]] = {
    # Vanguard's Key Information Document of 23 Aug 2024, IE00BFMXXD54, read in a bank's copy
    # (Vanguard's own sites refuse an automated read); its link is in docs/lanes/grid.md.
    "VUAG": (
        "Income from the ETF Shares will be reinvested and reflected in the price of shares"
        " in the ETF.",
        date(2026, 12, 30),
    ),
    # iShares' own factsheet of Nov 2026, IE00B4ND3602, its file
    # sgln-ishares-physical-gold-etc-fund-fact-sheet-en-gb.pdf
    "SGLN": ("Use of Income : No Income", date(2026, 12, 30)),
}
A_MONTH_LONG = 31  #: days a month's own short rate stands for
OPENS_AGREE = Decimal("0.02")  #: two sources' opens of one day differ by up to 0.015; a fund's
#: dividends, left out of its opens, by far more


class Waits(ValueError):
    """A row whose prices are not held as its card needs them: what is missing, in its words."""


@dataclass(frozen=True)
class Fed:
    """A row's decisions on its own grid, a day by line, and how it trades them."""

    closes: Grid
    days: tuple[date, ...]
    decided: Grid
    same_close: bool
    how: How | None
    warm: int  #: the sessions it still needs, from the grid's first day, before it can decide
    said: str  #: the row's own words: its variant, funds, years, fill and prices
    whole: Fed | None = None  #: from the first day all is held, where it is judged from a later one

    def trades(self) -> dict[str, Any]:
        """How it trades, by the names `judge_strategies.Decided` has for it."""
        told = {"same_close": self.same_close, "how": self.how, "warm": self.warm}
        return told | {"days": self.days}

    def register(self, name: str) -> None:
        """Put the row where every rung reads the strategy judged, its whole history beside."""
        whole = self.whole and judge_strategies.Decided(
            self.whole.closes, self.whole.decided, **self.whole.trades()
        )
        judge_strategies.register(name, self.closes, self.decided, **self.trades(), whole=whole)


def names() -> frozenset[str]:
    """Every card written as a row, by its id."""
    return frozenset(path.stem for path in card_rows.CARDS.glob("*.toml"))


def gate(name: str) -> str | None:
    """Why a name may not enter a set of strategies, before any price is read, or None."""
    if name not in names():
        return f"{UNCONFIRMED}it has no faithful card's row"
    if why := card_freeze.unconfirmed(name):
        return UNCONFIRMED + why
    return UNFROZEN + why if (why := card_freeze.refusal(name)) else None


def read(name: str, door: Door) -> Fed:
    """The row on its own grid, from the first day all it needs is held or the first its card asks
    to be judged, the whole of it kept beside; `Waits` names all that is missing."""
    row = card_rows.one(name, card_rows.CARDS)
    lines = [MARKET, *(f for f in row.lines if f not in (MARKET, CASH)), CASH]
    if "prices" not in row.says:
        raise Waits(f"{WAITS}its row does not say which prices its signals read")
    held = {f: _bars(door, f, True) for f in dict.fromkeys((*lines, *row.reads))}
    adjusted = row.says["prices"] == "with_dividends"
    signals = {f: held[f] if adjusted else _bars(door, f, False) for f in row.reads}
    if isinstance(row.when, Window):  #: a list's dates are needed as its prices are
        known = row.when.known
        signals = {f: [bar for bar in bars if bar.day >= known] for f, bars in signals.items()}
    _may_hold(row)
    market = _market(row)
    own = {f: held[f] for f in (MARKET, *row.lines, *row.reads)}
    first = max(_start(f, bars, market) for f, bars in [*own.items(), *signals.items()])
    _enough(row, signals, first)
    end = max(own[f][-1].day for f in row.lines)
    if market == "LSE":
        _new_york({**own, CASH: held[CASH]}, signals, first, end)
    kept = {f: b for f, b in signals.items() if not _aligned(f, market)}
    history = (
        _sessions(kept, venue=market)
        if kept
        else venues.sessions(market, min(_start(f, b, market) for f, b in signals.items()), end)
    )
    signals = {f: _grid(f, bars, history, market) for f, bars in signals.items()}
    days = _sessions({f: b for f, b in own.items() if not _aligned(f, market)}, first, market)
    if days != history[bisect_left(history, first) :]:
        raise Waits(f"{WAITS}its signals and its gains are not held for the same sessions")
    wants = row.asked([signals[f] for f in row.reads], history)[-len(days) :]
    decided = np.zeros((len(days), len(lines)), dtype=np.int64)
    for at, fund in enumerate(row.lines):
        decided[:, lines.index(fund)] = np.floor(wants[:, at] * FULL + 1e-6)
    closes, opens = _priced(held, lines, days, door, market)
    if row.fill == "next_open":
        for fund in lines:  #: SPY and cash too: they stand in the same grid of fills
            _opens(fund, held[fund], _bars(door, fund, False))
    before = min(sum(bar.day < first for bar in bars) for bars in signals.values())
    whole = Fed(
        closes=closes,
        days=days,
        decided=decided,
        same_close=row.fill == "same_close",
        how=_how(row, opens),
        warm=max(1, row.warm + 1 - before),  #: the youngest fund it reads is the one waited for
        said=_said(row, days),
    )
    return _judged(row, whole)


def _priced(
    held: Series, lines: Sequence[str], days: Sequence[date], door: Door, market: str
) -> tuple[Grid, Grid]:
    """The row's closes and opens, a day by line, cash last, in the money the row is judged in."""
    grid = {f: _grid(f, held[f], days, market) for f in lines}
    cash = _cash(grid[CASH], days, door)
    closes, opens = (
        np.column_stack([*(_pence(grid[f], days, of) for f in lines[:-1]), cash[n]])
        for n, of in enumerate(("close", "open"))
    )
    return _in_pounds((closes, opens), lines, days, door, market)


def _judged(row: Row, whole: Fed) -> Fed:
    """The row on the days its card asks to be judged alone, all of them kept beside it: a gain made
    before the rule was printed is no proof of it, but a fall it took then is still its fall."""
    start = bisect_left(whole.days, row.says.get("judged_from", whole.days[0]))
    if start == 0:
        return whole
    if start == len(whole.days):
        raise Waits(f"{WAITS}no session is held from {row.says['judged_from']} on")
    part, days = slice(start, None), whole.days[start:]
    return Fed(
        closes=whole.closes[part],
        days=days,
        decided=whole.decided[part],
        same_close=whole.same_close,
        how=whole.how and whole.how.days(part),
        warm=max(1, whole.warm - start),
        said=_said(row, days) + f"; crash and stress read from {whole.days[0]}",
        whole=whole,
    )


def _opens(fund: str, whole: Sequence[Bar], traded: Sequence[Bar]) -> None:
    """Refused unless every open with dividends in is held, inside its day, and stands to its close
    as the traded open does to the traded close: one adjusted on another scale is a false price."""
    at = {bar.day: bar for bar in traded}
    for bar in whole:
        if bar.open <= 0 or not bar.low <= bar.open <= bar.high:
            raise Waits(f"{WAITS}{fund} has no open inside its day on {bar.day}")
        if (raw := at.get(bar.day)) is None or raw.open <= 0:
            raise Waits(f"{WAITS}{fund}'s open on {bar.day} has no traded one to be held against")
        if abs((bar.open * raw.close) / (bar.close * raw.open) - 1) > OPENS_AGREE:
            raise Waits(f"{WAITS}{fund}'s open on {bar.day} is not adjusted as its close is")


def _how(row: Row, opens: Grid) -> How | None:
    """How the book trades it, where that is not at the close with the whole account compounding."""
    fixed, fills = (
        row.says.get("sum") == card_rows.FIXED,
        opens if row.fill == "next_open" else None,
    )
    return How(fills=fills, fixed=fixed) if fixed or fills is not None else None


def _said(row: Row, days: Sequence[date]) -> str:
    """What was judged, so no answer is read for another market, price or form of the rule."""
    form = f"{row.says['variant']}; " if "variant" in row.says else ""
    prices = str(row.says["prices"]).replace("_", " ")
    signal = f"{', '.join(row.reads)}, " if row.rule and row.reads != row.lines else ""
    falls = "".join(f"; {f} gains as its index falls, one for one each day" for f in _inverse(row))
    london = ""
    if _market(row) == "LSE":
        london = "; in pounds, all of New York at its close and the pound's of an earlier day"
    return (
        f"; {form}on {', '.join(row.lines)} from {days[0]} to {days[-1]}, decided on {signal}prices"
        f" {prices}, traded at {TRADED_AT[row.fill]}, gains with dividends"
        + falls
        + ("; the same sum each trade" if row.says.get("sum") else "")
        + london
    )


def _may_hold(row: Row) -> None:
    """Refused by name: a series that is only read held, or read for a trade at a close it is not
    known at; a leveraged fund; an inverse one in a row that does not say it is our variant; and a
    London row that trades at the close it decides on, beside prices of the day before."""
    known = _published()
    if held := [f for f in row.lines if f in known]:
        raise Waits(f"{WAITS}{held[0]} is a reference series, read and never held")
    if (late := [f for f in row.reads if f in known]) and row.fill == "same_close":
        raise Waits(f"{WAITS}{late[0]} is not known at that close: it closes after the exchange")
    if geared := [f for f in row.lines if _listed(f).leverage != 1]:
        raise Waits(f"{WAITS}{geared[0]} is leveraged, and the market rung is not given its index")
    if (short := _inverse(row)) and INVERSE not in row.says.get("variant", ""):
        raise Waits(f"{UNCONFIRMED}{short[0]} is an {INVERSE}, and its variant does not say so")
    if row.fill == "same_close" and _market(row) == "LSE":  #: its dollars' rate is yesterday's
        raise Waits(f"{WAITS}a London row cannot trade at that close: no dollar price is held then")


def _inverse(row: Row) -> list[str]:
    """The funds it holds that move against their index."""
    return [f for f in row.lines if _listed(f).inverse]


def _home(fund: str) -> str:
    """The venue a fund of the desk's list trades on: New York's when it has a United States line,
    London's when it has only a London one; the market, the cash fund and every reference series
    are New York's."""
    if fund in _published() or fund in (MARKET, CASH):
        return "US"
    if any(ln.symbol == fund and ln.venue == "US" for ln in universe.UNIVERSE):
        return "US"
    return "LSE" if fund in london_lines() else "US"


def london_lines() -> dict[str, Line]:
    """Every London line of the desk's lists, those it trades included, by its ticker."""
    return {x.symbol: x for x in (*POLLED_LINES, *universe.UNIVERSE) if x.venue == "LSE"}


def _market(row: Row) -> str:
    """The one venue whose sessions a row is judged on: London's when every fund it names is a
    London fund, else New York's; a row naming both markets waits."""
    named = {_home(f) for f in row.lines}
    if len(named) > 1:
        raise Waits(f"{WAITS}its funds name two markets, New York and London")
    return named.pop() if named else "US"


def _aligned(fund: str, market: str) -> bool:
    """Whether a fund is read on a market's sessions from another venue's closes: a New York series
    on London's sessions takes its last close from an earlier day."""
    return market == "LSE" and _home(fund) == "US"


def _start(fund: str, bars: Sequence[Bar], market: str) -> date:
    """The first day a series can be read on the market's sessions: a New York series on London's
    sessions from the first London session after its first close."""
    if not _aligned(fund, market):
        return bars[0].day
    return venues.sessions(market, bars[0].day + timedelta(1), bars[0].day + timedelta(14))[0]


def _in_pounds(
    grids: tuple[Grid, Grid], funds: Sequence[str], days: Sequence[date], door: Door, market: str
) -> tuple[Grid, Grid]:
    """A London row's prices in pounds, each day's: a dollar one at the desk's one rate, from the
    pound's last close before that day. A New York row's stay as they are, in dollars."""
    if market != "LSE":
        return grids
    try:
        pound = [bar for bar in door(POUND) if DOLLARS[0] < bar.close < DOLLARS[1]]
    except ValueError as why:
        raise Waits(f"{WAITS}the pound's price in dollars is not held: {why}") from why
    known, rates = [bar.day for bar in pound], list[float]()
    for day in days:
        at = bisect_left(known, day)
        rate = carry.pounds_per_dollar({b.day: b.close for b in pound[max(at - 1, 0) : at]}, day)
        if rate is None:
            raise Waits(f"{WAITS}the pound's price in dollars is not held before {day}")
        rates.append(float(rate))
    dollar = np.array(rates)
    own = {fund for fund, line in london_lines().items() if line.currency == "GBP"}
    each = np.column_stack([dollar**0 if fund in own else dollar for fund in funds])
    closes, opens = (np.rint(grid * each).astype(np.int64) for grid in grids)
    return closes, opens


def _new_york(own: Series, signals: Series, first: date, end: date) -> None:
    """The New York series beside a London row, each on New York's own sessions before it is laid on
    London's: one with a gap, or that ends before the last New York session before `end`, waits by
    name, its older close never shown in the place of one it lacks."""
    until = venues.sessions("US", end - timedelta(14), end - timedelta(1))[-1]
    since = venues.sessions("US", first - timedelta(14), first - timedelta(1))[-1]
    for series, begun in ((own, since), (signals, date.min)):
        for fund, bars in series.items():
            if _home(fund) != "US":
                continue
            if bars[-1].day < until:
                raise Waits(f"{WAITS}{fund} ends {bars[-1].day}, New York's last is {until}")
            _sessions({fund: bars}, max(begun, bars[0].day))


def _grid(fund: str, bars: Sequence[Bar], days: Sequence[date], market: str) -> Sequence[Bar]:
    """A fund's bars on the market's sessions: a New York series takes, for each session, its last
    close from an earlier day, never one not yet known, and fills an open at that close, never at
    the older open before it; any other is held as it is."""
    if not _aligned(fund, market):
        return bars
    ordered = [bar.day for bar in bars]
    early = [
        replace(bars[at], day=day, open=bars[at].close)
        for day in days
        if (at := bisect_left(ordered, day) - 1) >= 0
    ]
    if not early:
        raise Waits(f"{WAITS}{fund} has no close from an earlier New York day")
    return early


def _published() -> dict[str, Line]:
    """The series kept each night to be read alone: indexes, currencies, futures and yields."""
    return {line.symbol: line for line in universe.REFERENCE_SERIES}


def _reference(door: Door, line: Line) -> Sequence[Bar]:
    """A reference series as published, on the exchange's sessions alone: it pays no dividend, and a
    currency has bars on days New York is shut."""
    try:
        bars = door(line)
    except ValueError as why:
        raise Waits(f"{WAITS}{line.symbol} as published is not held: {why}") from why
    kept = [bar for bar in bars if bar.day.year in venues.CALENDAR_YEARS["US"]]
    open_on = set(venues.sessions("US", kept[0].day, kept[-1].day)) if kept else set()
    if not open_on:
        raise Waits(f"{WAITS}{line.symbol} as published is not held")
    return [bar for bar in kept if bar.day in open_on]


def _listed(fund: str, venue: str = "") -> Line:
    """The desk's own line for a fund on a venue, its home by default."""
    venue = venue or _home(fund)
    us = {ln.symbol: ln for ln in universe.UNIVERSE if ln.venue == "US"}
    listed = london_lines() if venue == "LSE" else us
    if fund not in listed:
        raise Waits(f"{WAITS}{fund} is no fund of the desk's list")
    return listed[fund]


def london_bars(fund: str, door: Door) -> Sequence[Bar]:
    """The London fund's daily bars with its dividends in, else ValueError saying why not."""
    listed = london_lines()
    if fund not in listed:
        raise ValueError(f"{fund} is no London fund of the desk's lists")
    if fund in PAYS_NOTHING:
        traded = getattr(door, "traded", None)
        held = traded(listed[fund]) if traded else ()
        if not held:
            raise ValueError(f"{fund} pays nothing, but its traded prices are not held")
        return list(held)
    missing = f"{fund}: no word of its dividends and no prices kept with them in"
    try:
        kept = door(replace(listed[fund], symbol=fund + TAG, adjusted=True))
    except ValueError as why:  #: the door's own word for a line it lacks
        raise ValueError(f"{missing}: {why}") from why
    if not kept:
        raise ValueError(missing)
    return list(kept)


def _bars(door: Door, fund: str, dividends: bool) -> Sequence[Bar]:
    """One fund's bars, with its dividends in or as traded; a reference series' as published."""
    if fund in (known := _published()):
        return _reference(door, known[fund])
    line, traded = _listed(fund), getattr(door, "traded", None)
    what = f"{fund} {'with its dividends in' if dividends else 'as traded'}"
    if not dividends and traded is None:
        raise Waits(f"{WAITS}{what}: this door does not serve it")
    try:
        if dividends and line.venue == "LSE":
            bars = london_bars(fund, door)
        else:
            bars = (
                door(replace(line, symbol=fund + TAG)) if dividends or not traded else traded(line)
            )
    except ValueError as why:  #: the door's own word for a line it lacks
        raise Waits(f"{WAITS}{what} is not held: {why}") from why
    if not bars:
        raise Waits(f"{WAITS}{what} is not held")
    return list(bars)


def _enough(row: Row, signals: Series, first: date) -> None:
    """Refused, each fund named, when the years the card asks to be judged on, or the sessions its
    rule reads before them, are not held."""
    asked = row.says.get("judged_from")
    if asked is None:
        return
    missing = [f"its funds are held together from {first}, not {asked}"] if first > asked else []
    for fund, bars in signals.items():
        before = sum(bar.day < asked for bar in bars)
        if before < row.warm:
            missing.append(f"{fund} holds {before} sessions before {asked}, {row.warm} are read")
    if missing:
        raise Waits(WAITS + "; ".join(missing))


def _sessions(series: Series, first: date | None = None, venue: str = "US") -> tuple[date, ...]:
    """The venue's sessions from `first`, or the earliest bar, to the last; a series that lacks one
    since it began, ends early, or holds a day the exchange was shut is refused by name."""
    begun = first or min(bars[0].day for bars in series.values())
    last = max(bars[-1].day for bars in series.values())
    days = venues.sessions(venue, begun, last)
    for fund, bars in series.items():
        since = days[bisect_left(days, bars[0].day) :]
        held = {bar.day for bar in bars if bar.day >= begun}
        if odd := sorted(set(since) ^ held):
            raise Waits(f"{WAITS}{fund}: {len(odd)} days lacking or no session, first {odd[0]}")
    return days


def _pence(bars: Sequence[Bar], days: Sequence[date], of: str) -> Grid:
    """One price of each day in whole pence."""
    at = {bar.day: getattr(bar, of) for bar in bars}
    if lost := [day for day in days if day not in at]:
        raise Waits(f"{WAITS}{len(lost)} sessions of a fund lacking, first {lost[0]}")
    return np.array([round(at[day] * 100) for day in days], dtype=np.int64)


def _cash(bars: Sequence[Bar], days: Sequence[date], door: Door) -> tuple[Grid, Grid]:
    """The cash fund's closes and opens; before its first day a price that grows into it at the
    month's own short rate, the same at both."""
    lead = [day for day in days if day < bars[0].day]
    closes, opens = (_pence(bars, days[len(lead) :], of) for of in ("close", "open"))
    if not lead:
        return closes, opens
    try:
        months = door(RATE_LINE)
    except ValueError as why:
        raise Waits(f"{WAITS}cash before {bars[0].day}: {why}") from why
    starts = [month.day for month in months]
    ages = [(day - starts[bisect_right(starts, day) - 1]).days for day in lead if starts]
    if not starts or starts[0] > lead[0] or max(ages) >= A_MONTH_LONG:
        raise Waits(
            f"{WAITS}cash before {bars[0].day}: the short rate is not held {lead[0]} to {lead[-1]}"
        )
    until, price, grown = bars[0].day, float(bars[0].close) * 100, list[int]()
    for day in reversed(lead):
        rate = float(months[bisect_right(starts, day) - 1].close) / 100
        price /= 1 + rate * (until - day).days / 365
        grown.append(round(price))
        until = day
    early = np.array(grown[::-1], dtype=np.int64)
    return np.concatenate((early, closes)), np.concatenate((early, opens))
