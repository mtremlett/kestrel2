"""store_parts - what judges a line's neighbouring bars for the one store, split from desk/store.py:
the bar and fault types, the limits of a move, and the pass that drops a bar or a run out of line
with its neighbours (a wrong unit, another currency) or keeps the move as a lasting fault."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from operator import attrgetter
from types import MappingProxyType

from desk.lines import Line

#: Neighbouring bars further apart than this (a fall of 37.5%, a rise of 60%) are no market move:
#: a wrong unit (pence among pounds), a bad print, or an unadjusted split of 2-for-1 or more.
JUMP = Decimal("1.6")
RECENT = 60  #: only a fault in the last this-many sessions parks a line; older bad days are listed
BLIP = 20  #: the longest run a hundredfold out of line with its neighbours that is bad days
FAR = 100 / JUMP  #: a price this many times, or this fraction of, its neighbour's close: a unit
#: A one-for-one line's closes in the day's pound-in-dollars ratio, within FX_STEP, are dollars
#: among pounds if the step lasts (IITU x0.662); a leveraged line's real crashes sit as near
#: (5QQQ x0.770), so only its stray bar is tested, within FX_FAR.
FX_STEP, FX_FAR = Decimal("0.05"), Decimal("0.10")
POUND_DAY = Decimal("0.02")  #: a day's close is the pound's rate on the day before's, within this
RATE_AGE = timedelta(days=7)  #: the newest pound in dollars a day is judged on is at most this old
Rates = Mapping[date, Decimal]  #: the pound's close in dollars, by day
NO_RATES: Rates = MappingProxyType({})
ASTRAY = "is out of line with the days either side: a wrong unit"


@dataclass(frozen=True)
class Bar:
    day: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


def upto(bars: Sequence[Bar], day: date) -> int:
    """How many of a line's bars, which run in day order, are dated by day: halved to it, never
    walked (27 Nov: each SimCity day walked every bar of every line, and grew with the days)."""
    return bisect_right(bars, day, key=attrgetter("day"))


@dataclass(frozen=True)
class Fault:
    day: date  #: the session it concerns
    what: str
    lasting: bool = False  #: a step in the price: wrong for every bar before it, however old
    noted: bool = False  #: a repair kept beside the bar that parks no line, however recent


def pound_on(rates: Rates, day: date) -> Decimal | None:
    """The pound's newest close in dollars on or before day, if no older than RATE_AGE: found by
    the days it may fall on, never by sorting every close for each bar judged (27 Nov)."""
    closes = (rates.get(day - timedelta(back)) for back in range(RATE_AGE.days + 1))
    return next((close for close in closes if close is not None), None)


def same_as_pound(ratio: Decimal, pound: Decimal | None, within: Decimal) -> bool:
    """The ratio of two closes is the pound's rate, or one over it, within the given fraction and
    nearer it than no move: with the pound near a dollar (late 2022) a day's move is no currency."""
    near = (abs(ratio / r - 1) for r in (pound, 1 / pound)) if pound is not None else ()
    return any(off <= within and off < abs(ratio - 1) for off in near)


def _agree(line: Line, before: Bar, onward: Sequence[Bar], rates: Rates) -> bool:
    """Neighbouring bars could both be true: each one's range lies within a market's move of the
    other's close, or the line records this close. A step as large as the pound's that lasts, every
    close of the next RECENT sessions still in the new unit, is a currency; the newest bar has no
    next, no step. onward: after, on."""
    after, ahead = onward[0], onward[1:][:RECENT]

    def near(bar: Bar, close: Decimal) -> bool:
        return close / JUMP <= bar.low and bar.high <= close * JUMP

    confirmed = dict(line.real_moves).get(after.day)
    if confirmed is not None:
        return round(after.close, 4) == round(confirmed, 4) and near(after, after.close)
    if after.day in line.requoted:
        return True  # a dated change of quote currency: the unit changed, the market did not
    pound = pound_on(rates, after.day)
    step = line.leverage == 1 and same_as_pound(after.close / before.close, pound, FX_STEP)
    if step and ahead and all(same_as_pound(b.close / before.close, pound, FX_FAR) for b in ahead):
        return False  # every close stays in the new unit: a move that came back is the market's
    return near(after, before.close) and near(before, after.close)


def moves(line: Line, bars: Sequence[Bar], rates: Rates = NO_RATES) -> tuple[date, ...]:
    """The days in a line's kept bars whose bar and the one kept before it cannot both be true, by
    a move further than the store believes a market makes that the line does not record. They are
    the moves a line is parked for until confirmed, judged on the bars as kept: where a frozen run
    was dropped, the bars either side of it are neighbours here."""
    links = [_agree(line, bars[n], bars[n + 1 :], rates) for n in range(len(bars) - 1)]
    return tuple(bar.day for bar, ok in zip(bars[1:], links, strict=True) if not ok)


def pound_days(line: Line, bars: Sequence[Bar], rates: Rates) -> tuple[date, ...]:
    """The days a one-for-one pound line's close stands from the day before by the pound's rate, or
    one over it, within POUND_DAY, that the line does not record as a move or a change of quote:
    dollar days among pounds, kept in the bars. A dollar or leveraged line, or no rate: none."""
    if line.currency != "GBP" or line.leverage != 1:
        return ()
    recorded = {day for day, _ in line.real_moves} | line.requoted
    return tuple(
        after.day
        for before, after in zip(bars, bars[1:], strict=False)
        if after.day not in recorded
        and same_as_pound(after.close / before.close, pound_on(rates, after.day), POUND_DAY)
    )


def _hundredfold(price: Decimal, close: Decimal) -> bool:
    """The price is FAR times, or one over FAR of, the close: in another unit."""
    return price >= close * FAR or price * FAR <= close


def _far(bar: Bar, close: Decimal, rate: Decimal | None) -> bool:
    """Some price of the bar sits in another unit from close: no market moves that far. The pound's
    rate is another unit's (dollars among pounds), when the close is so; None (a leveraged line
    whose real crashes sit as near it) is not tried."""
    hundredfold = any(_hundredfold(p, close) for p in (bar.open, bar.high, bar.low, bar.close))
    return hundredfold or same_as_pound(bar.close / close, rate, FX_FAR)


def astray(bar: Bar, close: Decimal) -> bool:
    """The bar's close is in another unit from a neighbouring close: no market moves so far."""
    return _hundredfold(bar.close, close)


def _stray(at: int, links: Sequence[bool]) -> bool:
    """A bar out of line with every neighbour, where links[n] says bars n and n+1 agree. An end
    bar is a stray only if its one neighbour agrees with the bar beyond; of two, neither is."""
    left = links[at - 1] if at > 0 else None
    right = links[at] if at < len(links) else None
    if left is None or right is None:
        own, beyond = (right, links[1:2]) if left is None else (left, links[-2:-1])
        return own is False and list(beyond) == [True]
    return not left and not right


def _untraded(kept: list[Bar], bar: Bar, rate: Decimal | None, faults: list[Fault]) -> None:
    """No trade states no price: kept bars of no volume in another unit give way to a traded bar."""
    while kept and kept[-1].volume == 0 < bar.volume and _far(bar, kept[-1].close, rate):
        day = kept.pop().day
        faults.append(Fault(day, f"{day} {ASTRAY}: it has no volume"))


def _unconfirmed(
    line: Line, kept: list[Bar], sound: Sequence[Bar], faults: list[Fault], rates: Rates
) -> None:
    """The newest bar has no close after it: a step the pound's size is kept, and parks the line
    until a later bar confirms it (R-RUNNER-492)."""
    if len(kept) > 1 and kept[-1] is sound[-1] and line.leverage == 1:
        last, pound = kept[-1], pound_on(rates, kept[-1].day)
        if same_as_pound(last.close / kept[-2].close, pound, FX_STEP):
            faults.append(Fault(last.day, f"{last.day} unconfirmed: a step the pound's size"))


def _opening(line: Line, sound: Sequence[Bar], rates: Rates) -> int:
    """How many of a line's first bars are a short run in another unit: dollars before a long run of
    pounds that follows (XMWX, 27 and 28 August 2024). The run is under BLIP bars, agrees within
    itself and traded (untraded bars give way in `_untraded`), and the RECENT sessions after it
    agree with each other in the other unit."""
    for k in range(1, min(BLIP - 1, len(sound) - RECENT - 1) + 1):
        rate = pound_on(rates, sound[k].day) if line.leverage == 1 else None
        if _far(sound[k], sound[0].close, rate) and any(b.volume for b in sound[:k]):
            links = [
                _agree(line, sound[n], sound[n + 1 :], rates) for n in range(k - 1, k + RECENT)
            ]
            return (
                k
                if links[1:] == [True] * RECENT and not links[0] and _inside(line, sound[:k], rates)
                else 0
            )
    return 0


def _opened(line: Line, sound: Sequence[Bar], faults: list[Fault], rates: Rates) -> Sequence[Bar]:
    """The bars after a short opening run in another unit, that run named as the wrong unit."""
    opening = _opening(line, sound, rates)
    faults += [Fault(odd.day, f"{odd.day} {ASTRAY}") for odd in sound[:opening]]
    return sound[opening:]


def _inside(line: Line, run: Sequence[Bar], rates: Rates) -> bool:
    """The bars of a run each agree with the next."""
    return all(_agree(line, run[n], run[n + 1 :], rates) for n in range(len(run) - 1))


def _price_told(bar: Bar, last: Bar, rate: Decimal | None) -> str:
    """Words naming the high or low that stands too far from the other's close, when the two
    closes themselves are within a market's move and not a pound's rate apart; else empty."""
    if not 1 / JUMP <= bar.close / last.close <= JUMP or same_as_pound(
        bar.close / last.close, rate, FX_FAR
    ):
        return ""
    for name, price, close, other in (
        ("high", bar.high, last.close, "close"),
        ("low", bar.low, last.close, "close"),
        ("high", last.high, bar.close, "next close"),
        ("low", last.low, bar.close, "next close"),
    ):
        if not close / JUMP <= price <= close * JUMP:
            words = "{} moved: the {} of {} is too far from the {} of {}"
            return words.format(bar.day, name, price, other, close)
    return ""


def _priced(line: Line, sound: Sequence[Bar], faults: list[Fault], rates: Rates) -> list[Bar]:
    """Drop a bar, or a short run, a hundredfold out of line with the days either side or in the
    other currency; keep any other move, a one-day crash too, as a lasting fault until recorded."""
    sound = _opened(line, sound, faults, rates)
    links = [_agree(line, sound[n], sound[n + 1 :], rates) for n in range(len(sound) - 1)]
    kept: list[Bar] = []
    resume = 0
    for at, bar in enumerate(sound):
        if at < resume:
            continue
        rate = pound_on(rates, bar.day) if line.leverage == 1 else None
        if _stray(at, links) and _far(bar, sound[at - 1 if at else 1].close, rate):
            faults.append(Fault(bar.day, f"{bar.day} {ASTRAY}"))
            continue
        _untraded(kept, bar, rate, faults)
        if kept and not _agree(line, kept[-1], sound[at:], rates):
            back = at + 1 < len(sound) and _agree(line, kept[-1], sound[at + 1 :], rates)
            if bar.volume == 0 and back:  # no trade states no price (2MU, 24 October 2025)
                faults.append(Fault(bar.day, f"{bar.day} {ASTRAY}: it has no volume"))
                continue
            unit = _far(bar, kept[-1].close, rate)
            dollars = same_as_pound(bar.close / kept[-1].close, rate, FX_FAR)  # a run in dollars
            reach = len(sound) if dollars else min(at + 1 + BLIP, len(sound))
            ahead = range(at + 1, reach if unit else at + 1)
            resume = next((n for n in ahead if not _far(sound[n], kept[-1].close, rate)), at)
            faults += [Fault(odd.day, f"{odd.day} {ASTRAY}") for odd in sound[at:resume]]
            if resume > at:
                continue
            what = _price_told(bar, kept[-1], rate) or (
                f"{bar.day} moved from {kept[-1].close} to {bar.close}: a split the archive "
                "did not adjust, a change of currency, or a real move the line does not record"
            )
            faults.append(Fault(bar.day, what, lasting=True))
        kept.append(bar)
    _unconfirmed(line, kept, sound, faults, rates)
    return kept
