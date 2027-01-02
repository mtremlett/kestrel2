"""reproduce - THE AUTHOR'S OWN RESULT: the desk's code run on the author's market over the
author's period, counted as the author counted, and set beside the figure the author printed.
It comes before a published rule is judged on the desk's market: the first rung waits for it.

The published rules (`lab/published.py`) hold the code to the rule's words on short series
worked by hand. This holds it to the author's result: the same code on the same market over
the same years should give what the book gives. Where it does not, the rule as coded, the
prices or the way of counting differ from the author's, and a verdict on the desk's own
market would be a verdict on something else.

A FIGURE is the author's (or, labelled so, a replication's: SECOND HAND below), written down
before anything is run: the source, the market, the period, where the test fills an order,
each number printed, and how near the desk's must come to be called the same. How near is
fixed with the figure and never after a run.

COUNTED AS THE AUTHOR COUNTED. An author's figure is nearly always before any cost, and is
filled where the author says. The numbers made here are that arithmetic and nothing else:
they say whether the code is the author's, never what the rule would earn. What it would
earn is the first rung's to say (`lab/rung.py`), after every cost, and no number from this
module is a result of the desk's. Points gained are in the price as the bars carry it, so a
figure in points is met only on prices as the author's were: old prices scaled down for the
dividends paid since give nearly the same gains per cent, and far fewer points.

The rule is shown every bar the line has up to the period's end, so history before the
period warms it, and a trade belongs to the period it was bought in. A trade is counted once
both its fills fall on bars the rule was shown: one still held at the end is not, unless the
figure says its author counts it (`held`): then it is marked at that last close, and one already
held on his first day is counted from that day's close. An author
whose averages were warm on his market's first day had history before it: the figure names that
WARM line (the index a fund follows), whose bars before that day, scaled to the market's close
on it, warm the rule; the calendar is held to the market's own bars, the warm line's to its own
entry; a trade the warm bars open is the market's from its first day. Double 7's on SPY so
make Connors' 153 trades; unwarmed, 140 (4 Dec).

An author who read his signals on one line and held another (the golden cross on the S&P 500
index, held in SPY) has a figure that names that SIGNAL line: the rule is shown its bars alone,
each buy and sale is filled and marked on the market he held, on the same day, and every number
comes from that market's own prices. Both lines hold the period's every session.

A FIGURE MAY NAME THE FIRST DAY ITS MARKET IS READ FROM (`opens`), where the store's older bars
have holes: none before it is read, and every session after it is asked for as of any figure.

AN AUTHOR WHO READ CLOSING PRICES ALONE (`closes`), as one who draws a channel on closes: the
rule is shown each day's close as that day's high and low. No such figure is filled at an open.

AN EPONYMOUS RULE IS COUNTED AS ITS AUTHOR COUNTED TOO (`published_epon`). Its author prints
what one pound put in did, not trade by trade: compounded a year, the deepest fall from a high
and the time in the market, each on the counted trades' pound marked at every close of the
period, out of the market earning nothing, or where a figure names the one bills line
(`lab/bills.py`) as its CASH (Faber's cash earned bills, R-RUNGS-57), a
twelfth of each month's rate for each month held, each day its share. A month's bar is its last
close: a line of monthly averages, as Shiller's is, is not an author's month-end market, and falls
47.5% under Faber's rule where his month-end closes fall 42.2%.

NOTHING IS CALLED A REPRODUCTION THAT COULD NOT BE ONE. Refused loudly: bars that miss a
session, or hold a bar on a day that is none, from the first bar the rule is shown to the
period's end (the one calendar says which days those are; a market of a bar a month holds one on
each month's first day, R-RUNGS-56); code that is not
the published rule; a period in which the rule made no trade. One number outside its
nearness and the figure is not reproduced, and each number made is given beside the author's.

THE FIRST RUNG WAITS (`settled`) until every such figure's reproduction is handed over: of the
figure as it is on file, made by the code as it now is, and the same in every number. A rule with
no figure on file is judged, and its verdict says that no author's result stands behind it. What
is handed over is `reproduce`'s own answer: the rung does not read the author's bars again.

A FIGURE GOES ON FILE only from the page that printed it, the author's or a replication's,
read at the time and never from memory, and only once the desk holds the rule as the page
tests it and the author's market over the author's period: a figure on file stops every
verdict on its rule until it is reproduced. A figure read and waiting for either is
written down, with how near is the same, in `docs/DECISIONS.md` and never in this module.

SECOND HAND, AND LABELLED SO (his ruling, 14 November 2026: no book is bought). Where an
author's table is not to be had free, the best replication somebody else has published stands
in: a figure whose `hand` is SECOND, its source saying who ran it and when. Where two such
sources of one test (the same rule, market, period and fills) print different numbers, the
range they give is the figure (`Stated.between`), and the desk's must land inside it.
"""

from __future__ import annotations

import enum
import hashlib
from calendar import monthrange
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal, localcontext

from desk import lines, venues
from desk.lines import Line
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import bills, cell, market, published, published_epon, shiller
from lab.cell import Cell, Key, Trade
from lab.universe_history import SPX_LINE

#: The S&P 500 index with its own daily highs and lows, an archive series never traded, which
#: `market.line_for` does not know; `SPX_LINE` holds closes alone.
_GSPC = next(line for line in lines.ARCHIVE_SERIES if line.symbol == "^GSPC")
_GOLD = next(line for line in lines.ARCHIVE_SERIES if line.symbol == "GC=F")  #: gold's future


class Fill(enum.Enum):
    """Where the author's test fills an order the rule gives after a close."""

    CLOSE = 0  #: at that close
    NEXT_OPEN = 1  #: at the next bar's open, as the desk itself fills
    NEXT_CLOSE = 2  #: at the next bar's close


class Hand(enum.Enum):
    """Whose test printed a figure's numbers; the words name them where a number is missed."""

    AUTHOR = "the author's"
    SECOND = "the replication's"  #: somebody else's published run of the author's rule


class Measure(enum.Enum):
    """A number an author prints of a test."""

    TRADES = "trades"
    WINNERS = "trades that gained, per cent"
    MEAN_GAIN = "mean gain a trade, per cent"
    NET_POINTS = "points gained, every trade's together"
    CAGR = "compounded a year, per cent"
    DRAWDOWN = "deepest fall from a high, per cent"
    INVESTED = "time in the market, per cent"


@dataclass(frozen=True)
class Stated:
    measure: Measure
    value: Decimal  #: as printed; the middle of the range, where sources disagree
    within: Decimal  #: how far from it the desk's may lie and be the same, fixed beforehand

    @classmethod
    def between(cls, measure: Measure, low: Decimal, high: Decimal) -> Stated:
        """Sources that disagree: the same is anywhere from the least printed to the most."""
        if not (low.is_finite() and high.is_finite() and low <= high):
            raise ValueError(f"{measure.value}: no range runs from {low} to {high}")
        with localcontext(ARITHMETIC):
            return cls(measure, (low + high) / 2, (high - low) / 2)


@dataclass(frozen=True)
class Figure:
    strategy: str
    source: str  #: the author, the work, and the table or page the numbers are printed on
    line: Line  #: the author's market
    start: date  #: the author's period: the first day a buy belongs to it,
    end: date  #: and the last bar the rule is shown
    fill: Fill
    stated: tuple[Stated, ...]
    hand: Hand  #: the author's own table, or a replication standing in for it
    warm: Line | None = (
        None  #: the line whose history the author's averages had before his market's
    )
    monthly: bool = False  #: the author's market is a bar a month, each on its month's first day
    cash: Line | None = None  #: the bills line the author's cash earned, or None: it earned nothing
    #: his prices as traded, never with dividends added back (`history_bars.Daily.traded`)
    traded: bool = False
    #: he counts a position held on his first day, from that close, or still on his last, to it
    held: bool = False
    signal: Line | None = None  #: the line he read his signals on, where not the one he held
    opens: date | None = None  #: the first day his market is read from, none before it
    closes: bool = False  #: he read closes alone: each day's close is its high and low

    def __post_init__(self) -> None:
        if self.strategy not in {*published.PUBLISHED, *published_epon.EPONYMOUS_PUBLISHED}:
            raise ValueError(f"{self.strategy}: no published rule on file for a figure to be of")
        if not self.source.strip():
            raise ValueError(f"{self.strategy}: a figure with no source is nobody's result")
        if self.signal is not None and self.warm is not None:
            raise ValueError(f"{self.source}: a signal line has its own history: it takes no warm")
        if self.opens is not None and self.opens > self.start:
            raise ValueError(f"{self.source}: read from a day after its years begin")
        if self.closes and self.fill is Fill.NEXT_OPEN:
            raise ValueError(f"{self.source}: read on closes alone: it names no open to fill at")
        measures = [stated.measure for stated in self.stated]
        if not measures:
            raise ValueError(f"{self.source}: a figure that states no number")
        if len(set(measures)) != len(measures):
            raise ValueError(f"{self.source}: a figure that states one number twice")
        self._bounded()

    def _bounded(self) -> None:
        """Each number stated is a number, and how near is never below nothing."""
        for stated in self.stated:
            if not (stated.value.is_finite() and stated.within.is_finite()):
                raise ValueError(f"{self.source}: {stated.measure.value} is stated by no number")
            if stated.within < 0:
                raise ValueError(f"{self.source}: nothing lies nearer than nothing to a number")


@dataclass(frozen=True)
class Found:
    stated: Stated
    measured: Decimal  #: the desk's code, counted as the author counted

    @property
    def same(self) -> bool:
        return abs(self.measured - self.stated.value) <= self.stated.within


@dataclass(frozen=True)
class Reproduction:
    figure: Figure
    key: Key  #: the code, this module's with the rule's, and the bars that made it
    found: tuple[Found, ...]  #: each number the author stated, with the desk's beside it

    def __post_init__(self) -> None:
        if tuple(found.stated for found in self.found) != self.figure.stated:
            raise ValueError(f"{self.figure.source}: not the figure's numbers, each as stated")

    @property
    def reproduced(self) -> bool:
        return all(found.same for found in self.found)


#: The figures on file, each read from the page that printed it, its nearness fixed then (#141);
#: those read and waiting are in `docs/DECISIONS.md`, each with the market or rule it waits for.
FIGURES: tuple[Figure, ...] = (
    Figure(
        "connors_double_7",
        "Connors and Alvarez, Short Term Trading Strategies That Work (2008), chapter 10, page 70",
        market.line_for("SPY"),
        date(1993, 1, 29),  #: SPY's first day, as printed; its end is not printed: the chapter's
        date(2007, 12, 31),  #: other tables end with 2007, and SPY is under its average in 2008
        Fill.CLOSE,
        (
            Stated(Measure.TRADES, Decimal(153), Decimal(5)),
            Stated(Measure.WINNERS, Decimal("80.4"), Decimal("1.5")),
            Stated(Measure.MEAN_GAIN, Decimal("0.85"), Decimal("0.05")),
            Stated(Measure.NET_POINTS, Decimal("122.36"), Decimal(10)),
        ),
        Hand.AUTHOR,
        SPX_LINE,  #: its 200-day average buys from 12 February 1993: warm on SPY's first day
        traded=True,  #: on SPY's total return 84.37 points, not his 122.36 (8 Dec)
    ),
    Figure(
        "faber_tactical",
        "Faber, A Quantitative Approach to Tactical Asset Allocation, the February 2013 update, "
        + published_epon.TESTED["faber_tactical"].page,
        shiller.MONTH_END_LINE,  #: the S&P 500's total return on each month's last close
        date(1901, 1, 1),
        date(2012, 12, 1),  #: 1901-2012, a bar a month, dated its first day
        Fill.CLOSE,
        (
            Stated(Measure.CAGR, Decimal("10.18"), Decimal("0.5")),
            Stated(Measure.DRAWDOWN, Decimal("50.29"), Decimal(3)),  #: Figure 7, page 23
            Stated(Measure.INVESTED, Decimal(70), Decimal(5)),  #: "approximately 70%"
        ),
        Hand.AUTHOR,
        monthly=True,
        cash=bills.RATE_LINE,  #: out of the market, his cash earned bills
    ),
    Figure(
        "connors_rsi2",
        "Empirica Lab, RSI-2 on SPY, its split before 2009, " + published_epon.RSI2_TO_2009.page,
        market.line_for("SPY"),
        date(1993, 1, 29),
        date(2008, 12, 31),  #: the page's split: none of the sealed last year (it takes 2 bps)
        Fill.CLOSE,
        tuple(  #: each nearness the one on file for its measure: Double 7's, and Faber's fall
            Stated(Measure[name], value, Decimal(near))
            for (name, value), near in zip(
                published_epon.RSI2_TO_2009.figures.items(), ("5", "1.5", "0.05", "3"), strict=True
            )
        ),
        Hand.SECOND,
    ),
    Figure(
        "trend_50_200",
        "Arthur Hill, Crossing to the Dark Side, StockCharts, June 2016, Testing the Golden "
        "Cross, " + published_epon.TESTED["trend_50_200"].page,
        SPX_LINE,  #: he names no fill, dividends or cash: ours, at the close, price alone, none
        date(1991, 1, 1),
        date(2015, 12, 31),
        Fill.CLOSE,
        (  #: fixed on 31 December: one trade, two winners in a hundred, then 0.5, 3 and 5
            Stated(Measure.TRADES, Decimal(11), Decimal(1)),
            Stated(Measure.WINNERS, Decimal("90.9"), Decimal(2)),  #: "10 winners and just 1 loser"
            Stated(Measure.CAGR, Decimal("8.48"), Decimal("0.5")),
            Stated(Measure.DRAWDOWN, Decimal(20), Decimal(3)),  #: "around -20%"
            Stated(Measure.INVESTED, Decimal(75), Decimal(5)),
        ),
        Hand.AUTHOR,
        held=True,  #: a position held on his last day is counted, at that close
    ),
    Figure(
        "rsi2_pullback",
        "Markus, TraderMarkus, Mean reversion trading strategy, 17 November 2026, table "
        '"RSI(2) below 5", column 1989 to 2011, '
        + published_epon.SECONDARY["rsi2_pullback"][0].page,
        SPX_LINE,  #: he names no fill: ours, at the close, said so; the index warms its averages
        date(1989, 1, 1),
        date(2011, 12, 31),
        Fill.CLOSE,
        (  #: fixed on 1 January 2027, before any run: the desk's count, his 0.05 put back
            Stated(Measure.TRADES, Decimal(95), Decimal(3)),
            Stated(Measure.WINNERS, Decimal(85), Decimal("1.5")),
            Stated(Measure.MEAN_GAIN, Decimal("0.88"), Decimal("0.05")),
            Stated(Measure.CAGR, Decimal("6.8"), Decimal("0.5")),
            Stated(Measure.DRAWDOWN, Decimal("14.2"), Decimal(3)),
            Stated(Measure.INVESTED, Decimal("5.8"), Decimal("0.5")),
        ),
        Hand.SECOND,
        cash=bills.RATE_LINE,  #: out of the market, his cash earned bills
    ),
    Figure(
        "supertrend_10_3",
        "Markus, TraderMarkus, The Setup Lab, test 17, 23 December 2026, counted from its list "
        "of every trade, 1994 to 2024, " + published_epon.TESTED["supertrend_10_3"].page,
        _GSPC,  #: the rule's range needs highs and lows; 1993, the store's first year, warms it
        date(1994, 1, 1),
        date(2024, 12, 31),  #: clear of the sealed last year
        Fill.NEXT_CLOSE,  #: the page: "each trade happens at the next day's close"
        (  #: fixed on 1 January 2027, before any run, each the nearness on file for its measure
            Stated(Measure.TRADES, Decimal(131), Decimal(5)),
            Stated(Measure.WINNERS, Decimal("50.4"), Decimal("1.5")),
            Stated(Measure.MEAN_GAIN, Decimal("1.11"), Decimal("0.05")),
            Stated(Measure.DRAWDOWN, Decimal("38.7"), Decimal(3)),
        ),
        Hand.SECOND,
    ),
    Figure(
        "bollinger_pullback",
        "Markus, TraderMarkus, The Setup Lab, test 7, 14 October 2026, counted from its list "
        "of every trade, 2010 to September 2016, "
        + published_epon.TESTED["bollinger_pullback"].page,
        _GOLD,
        date(2010, 1, 1),  #: the longest run of whole days the store's gold holds, cut to begin
        date(2016, 9, 30),  #: with a year and end with a quarter
        Fill.NEXT_CLOSE,  #: the page: "each trade happens at the next day's close"
        (  #: fixed on 1 January 2027, before any run, each the nearness on file for its measure
            Stated(Measure.TRADES, Decimal(31), Decimal(5)),
            Stated(Measure.WINNERS, Decimal("64.5"), Decimal("1.5")),
            Stated(Measure.MEAN_GAIN, Decimal("0.49"), Decimal("0.05")),
            Stated(Measure.DRAWDOWN, Decimal("15.6"), Decimal(3)),
        ),
        Hand.SECOND,
        opens=date(2009, 11, 24),  #: after the archive's last hole before 2010
    ),
    Figure(
        "donchian_channel_breakout",
        "Markus, TraderMarkus, The Setup Lab, test 15, 9 December 2026, counted from its list "
        "of every trade, 2010 to September 2016, "
        + published_epon.TESTED["donchian_channel_breakout"].page,
        _GOLD,
        date(2010, 1, 1),  #: the gold years already on file; no listed trade straddles an end
        date(2016, 9, 30),
        Fill.NEXT_CLOSE,  #: the page: "each trade happens at the next day's close"
        (  #: fixed on 1 January 2027, before any run, each the nearness on file for its measure
            Stated(Measure.TRADES, Decimal(27), Decimal(5)),
            Stated(Measure.WINNERS, Decimal("40.7"), Decimal("1.5")),
            Stated(Measure.MEAN_GAIN, Decimal("0.37"), Decimal("0.05")),
        ),
        Hand.SECOND,
        opens=date(2009, 11, 24),  #: after the archive's last hole before 2010
        closes=True,  #: the page draws its channel on closes
    ),
)


#: EPON's verified known answer (chat 507, 8 Dec): its figure on file, made afresh from the set's
#: own door, stands behind every EPON table (`ladder_table.publish`); Faber's waits for paid data
KNOWN = "connors_double_7"


def reproduce(
    figure: Figure,
    bars: Sequence[Bar],
    warm: Sequence[Bar] = (),
    cash: Sequence[Bar] = (),
    signal: Sequence[Bar] = (),
) -> Reproduction:
    """The figure's numbers as the desk's code makes them on the author's market, from the
    line's bars, oldest first, each beside the author's own; warmed, where the figure says so,
    by its warm line's bars before the market's first day; its cash, where it says so, earning
    the bills line's rate (a bar a month, its close the rate in percent a year); its signals,
    where it names a signal line, read on that line's bars."""
    published.proven(figure.strategy)
    if figure.opens is not None:
        bars = [bar for bar in bars if bar.day >= figure.opens]
    rates = _rates(figure, cash)
    c = Cell(figure.strategy, figure.line, figure.start, figure.end)
    whole = _warmed(figure, bars, warm)
    if (figure.signal is None) != (not signal):
        named = "no signal line" if figure.signal is None else f"signal line {figure.signal.symbol}"
        raise ValueError(f"{figure.source}: {named}, and {len(signal)} signal bars handed")
    shown = _shown(figure, whole, signal)
    told = replace(c, line=figure.signal or figure.line)
    #: a trade held as the years begin was bought before them: the record is asked from earlier
    since = min(shown[0].day, c.start) if figure.held else c.start
    record = cell.run(replace(told, start=since), shown)
    read = cell.shown(c, whole)
    first = min(figure.start, bars[0].day)
    _every_session(figure, figure.line, read, first, bars[0].day)  #: its own bars
    key = cell.key(c, whole)
    if figure.signal is not None:
        _every_session(figure, figure.signal, cell.shown(told, signal), first, first)
        both = key.data + cell.key(told, signal).data
        key = replace(key, data=hashlib.sha256(both.encode()).hexdigest())
    with localcontext(ARITHMETIC):
        fills = _fills(record.trades, read, figure)
        if not fills:
            raise ValueError(f"{figure.source}: {c} made no trade to set beside the figure")
        gains = [sold / bought - 1 for _, bought, _, sold in fills]
        made = {
            Measure.TRADES: Decimal(len(gains)),
            Measure.WINNERS: Decimal(100 * sum(1 for gain in gains if gain > 0)) / len(gains),
            Measure.MEAN_GAIN: 100 * sum(gains, Decimal(0)) / len(gains),
            Measure.NET_POINTS: sum((sold - bought for _, bought, _, sold in fills), Decimal(0)),
        }
        if any(stated.measure in _POUND for stated in figure.stated):
            made |= _pound(fills, read, figure, rates)
    found = tuple(Found(stated, made[stated.measure]) for stated in figure.stated)
    return Reproduction(figure, key.rung(__name__), found)


def said(one: Reproduction) -> str:
    """The reproduction in words, for a results table: whose figure, and each number the desk's
    code made beside the author's, with how near it had to come."""
    numbers = "; ".join(
        f"{f.stated.measure.value} {f.measured:.2f} against {one.figure.hand.value} "
        f"{f.stated.value} (within {f.stated.within})"
        for f in one.found
    )
    verb = "reproduced" if one.reproduced else "NOT reproduced"
    return f"{verb}: {one.figure.hand.value} result, {one.figure.source}: {numbers}"


_POUND = (Measure.CAGR, Measure.DRAWDOWN, Measure.INVESTED)  #: one pound's path, made only if asked
_Legs = tuple[int, Decimal, int, Decimal]  #: bought and sold: the bar each fills on, its price


def _every_session(
    figure: Figure, line: Line, read: Sequence[Bar], first: date, since: date
) -> None:
    """Refuse a line whose bars from `since` are not the period's sessions from `first`."""
    traded = set(_calendar(figure, first))
    odd = sorted(traded ^ {bar.day for bar in read if bar.day >= since})
    if odd:
        raise ValueError(
            f"{figure.source}: {len(odd)} days of {line.symbol} from {first} are a "
            f"session with no bar or a bar on no session, the first {odd[0]}: not the "
            "author's market, so no reproduction"
        )


def _calendar(figure: Figure, first: date) -> Sequence[date]:
    """The days the author's market holds a bar, first to the period's end: its venue's sessions,
    or for a market of a bar a month, the first day of every month."""
    if not figure.monthly:
        return venues.sessions(figure.line.venue, first, figure.end)
    months = range(first.year * 12 + first.month - 1, figure.end.year * 12 + figure.end.month)
    return tuple(date(n // 12, n % 12 + 1, 1) for n in months)


def _rates(figure: Figure, cash: Sequence[Bar]) -> Mapping[date, Decimal] | None:
    """Each month's bills rate, by its first day, where the figure's cash earned them: read only
    from the one bills line, and handed only where the figure names it."""
    if figure.cash is not None and figure.cash != bills.RATE_LINE:
        raise ValueError(f"{figure.source}: {figure.cash.symbol} is not the bills line")
    if (figure.cash is None) != (not cash):
        named = "no cash line" if figure.cash is None else f"cash line {figure.cash.symbol}"
        raise ValueError(f"{figure.source}: {named}, and {len(cash)} cash bars handed")
    rates = {bar.day: bar.close for bar in cash}
    if len(rates) != len(cash):
        raise ValueError(f"{figure.source}: the bills line holds a month twice")
    return rates or None


def _warmed(figure: Figure, bars: Sequence[Bar], warm: Sequence[Bar]) -> Sequence[Bar]:
    """The author's market with its warm line's bars before its first day, each scaled by the two
    closes of that day: the rule's averages as warm on the first day as the author's were."""
    if not bars:
        raise ValueError(f"{figure.source}: no bars of {figure.line.symbol}, the author's market")
    if (figure.warm is None) != (not warm):
        named = "no warm line" if figure.warm is None else f"warm line {figure.warm.symbol}"
        raise ValueError(f"{figure.source}: {named}, and {len(warm)} warm bars handed")
    if not warm:
        return bars
    join = next((bar for bar in warm if bar.day == bars[0].day), None)
    if join is None:
        raise ValueError(f"{figure.source}: no warm bar on {bars[0].day}, the market's first")
    with localcontext(ARITHMETIC):
        k = bars[0].close / join.close
        scaled = [
            replace(bar, open=bar.open * k, high=bar.high * k, low=bar.low * k, close=bar.close * k)
            for bar in warm
            if bar.day < join.day
        ]
    return (*scaled, *bars)


def _shown(figure: Figure, whole: Sequence[Bar], signal: Sequence[Bar]) -> Sequence[Bar]:
    """What the rule is shown: the market's bars, or the signal line's; each day's close as its
    high and low where the author read closes alone."""
    read = whole if figure.signal is None else signal
    if not figure.closes:
        return read
    return [replace(bar, high=bar.close, low=bar.close) for bar in read]


def _fills(trades: Sequence[Trade], read: Sequence[Bar], figure: Figure) -> list[_Legs]:
    """Each counted trade's two legs before any cost, bought and sold, each the bar it fills on
    and its price, both filled where the author's test fills them; where the author counts what
    he holds, a leg outside his years is that of his first or last close."""
    at = {bar.day: n for n, bar in enumerate(read)}
    first = next(n for n, bar in enumerate(read) if bar.day >= figure.start)

    def leg(day: date) -> tuple[int, Decimal] | None:
        if figure.fill is Fill.CLOSE:
            return at[day], read[at[day]].close
        n = at[day] + 1
        if n == len(read):
            return None
        return n, read[n].open if figure.fill is Fill.NEXT_OPEN else read[n].close

    fills = []
    for trade in trades:
        #: over before his years: it may be before the market he held had a bar
        if trade.sold is not None and trade.sold < figure.start:
            continue
        early = trade.bought < figure.start  #: only a figure that counts what is held reads one
        sold = None if trade.sold is None else leg(trade.sold)
        if figure.held and sold is None:
            sold = len(read) - 1, read[-1].close
        bought = (first, read[first].close) if early else leg(trade.bought)
        if bought is None or sold is None or (early and sold[0] <= first):
            continue
        fills.append((*bought, *sold))
    return fills


def _pound(
    fills: Sequence[_Legs],
    read: Sequence[Bar],
    figure: Figure,
    rates: Mapping[date, Decimal] | None,
) -> dict[Measure, Decimal]:
    """One pound through the counted trades, marked at each close from the period's first bar,
    out of the market from a close to the next earning the bills' rates if any are given:
    compounded a year, its deepest fall from a high, and the share of closes it was in."""
    first = next(n for n, bar in enumerate(read) if bar.day >= figure.start)
    #: the day each close was made: a month's bar, dated its first day, closes on its last
    closed = [_month_end(bar.day) if figure.monthly else bar.day for bar in read]
    level, peak, deepest, held = Decimal(1), Decimal(1), Decimal(0), 0
    trades = iter(sorted(fills))
    trade = next(trades, None)
    for n in range(first, len(read)):
        if rates is not None and n > first and (trade is None or trade[0] >= n):
            level *= 1 + _bills(closed[n - 1], closed[n], rates)
        mark = level
        while trade is not None and trade[0] <= n:
            _, paid, sold, got = trade
            if n < sold:
                mark, held = level * read[n].close / paid, held + 1
                break
            level = mark = level * got / paid
            trade = next(trades, None)
        peak = max(peak, mark)
        deepest = max(deepest, 1 - mark / peak)
    years = Decimal((read[-1].day - read[first].day).days) / Decimal("365.25")
    return {
        Measure.CAGR: 100 * (level ** (1 / years) - 1),
        Measure.DRAWDOWN: 100 * deepest,
        Measure.INVESTED: Decimal(100 * held) / (len(read) - first),
    }


def _bills(since: date, until: date, rates: Mapping[date, Decimal]) -> Decimal:
    """What a pound in bills earns from one close's day to the next's, as an author's monthly
    bills pay: each day after the first close, to the second's, its share of a twelfth of its own
    month's rate, so a whole month held earns that twelfth. A month the bills line lacks is
    refused by its name, never taken as nothing."""
    earned = Decimal(0)
    for n in range(1, (until - since).days + 1):
        day = since + timedelta(n)
        rate = rates.get(day.replace(day=1))
        if rate is None:
            raise ValueError(f"the bills line holds no rate for {day:%B %Y}")
        earned += rate / 1200 / monthrange(day.year, day.month)[1]
    return earned


def _month_end(day: date) -> date:
    """The last day of the day's month."""
    return day.replace(day=monthrange(day.year, day.month)[1])


def missed(made: Sequence[Reproduction]) -> str:
    """Each number the code made that is outside its author's nearness, beside his, with how far
    it missed; empty when every figure was reproduced."""
    return "; ".join(
        f"{one.figure.source}: {f.stated.measure.value} {f.measured:.2f} against "
        f"{one.figure.hand.value} {f.stated.value}, missed by "
        f"{abs(f.measured - f.stated.value):.2f} (within {f.stated.within})"
        for one in made
        for f in one.found
        if not f.same
    )


def settled(strategy: str, made: Sequence[Reproduction]) -> tuple[Reproduction, ...]:
    """The authors' own results that stand behind a verdict on the rule: one for each of its
    figures on file, reproduced or missed (a miss is the reproduce rung's DOUBT, `missed`, and
    never promoted). Refused loudly while any figure waits, and for anything handed over that
    is not a reproduction of one of them by the code as it now is."""
    owed = [figure for figure in FIGURES if figure.strategy == strategy]
    for one in made:
        if one.figure not in owed:
            raise ValueError(f"{strategy}: {one.figure.source} is no figure on file for it")
        c = Cell(strategy, one.figure.line, one.figure.start, one.figure.end)
        if one.key != Key(c, cell.LOADED, one.key.data).rung(__name__):
            raise ValueError(
                f"{one.figure.source}: made over another market or period than the figure's, "
                "or by other code than this: run it again"
            )
    waiting = [figure.source for figure in owed if all(one.figure != figure for one in made)]
    if waiting:
        raise ValueError(f"{strategy}: no verdict before its published result: {waiting}")
    return tuple(dict.fromkeys(made))
