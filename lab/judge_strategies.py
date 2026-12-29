"""judge_strategies - THE TREND FOUR AND THE OTHER FOUR, WRITTEN DOWN AS PLAIN HOLDINGS.

Before any result is seen.

Each reads the closes (whole pence, a day by the ten broad kinds of `universe_parts.BROAD`, cash the
last) and says what it holds: basis points of the account a kind, the rest idle in cash. A rule
decides at a close from that close and the days before it, and the book holds it from the next
session (`held`), so no holding up to a day moves when later days are added. Every setting is ours,
each rule's author trades month-ends and we decide at every close. No real price is judged here."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Callable, Mapping
from dataclasses import astuple, dataclass, field, replace
from datetime import date, timedelta
from typing import Any, NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk import venues
from lab.judge_book import FULL, How
from lab.judge_sources import EVERY_CLOSE, MONTH_TURN
from lab.judge_sources import SOURCE_OF as SOURCES
from lab.universe_parts import BROAD

__all__ = ["EVERY_CLOSE", "MONTH_TURN", "SOURCES"]  #: kept in `judge_sources`, their one home
Grid = NDArray[np.int64]
Dates = NDArray[np.datetime64]
KINDS = len(BROAD)
RISKY = KINDS - 1  #: every kind but the last, cash
BONDS = 5  #: medium US Treasuries
AVERAGE_LONG, AVERAGE_SHORT = 200, 5  #: sessions
RISK_MONTHS = 36  #: monthly changes the risk-balanced holding's spread reads
MONTH_END_FROM = 25  #: day of the month
OWN_SWING_SESSIONS = 63  #: daily changes the by-risk blend's swing reads, 3 months (ours)
BLEND, DUAL, RANK, AVERAGE = (
    (21, 63, 252),
    252,
    (63, 126, 252),
    210,
)  #: sessions: 1, 3, 12, 10 months
#: sessions before the first holding decided on a whole look-back, for all but a card's own row
WARM_UP = 1 + max(*BLEND, DUAL, AVERAGE, *RANK)


def _past(closes: Grid, lag: int) -> Grid:
    """Each day's close `lag` sessions ago; the first `lag` days have none and read as 0."""
    out = np.zeros_like(closes)
    out[lag:] = closes[:-lag]
    return out


def _looks_up(closes: Grid) -> Grid:
    """How many of the 1-, 3- and 12-month looks show each risky kind up, a day by line."""
    looks = [_past(closes, lag)[:, :RISKY] for lag in BLEND]
    up = [(closes[:, :RISKY] > past) & (past > 0) for past in looks]
    return np.asarray(np.sum(up, axis=0), dtype=np.int64)


def trend_blend(closes: Grid) -> Grid:
    """Hurst, Ooi and Pedersen, 'A Century of Evidence on Trend-Following' (2017): a risky kind gets
    a ninth of the account, by the share of the 1-, 3- and 12-month looks that show it up."""
    return _padded(_looks_up(closes) * FULL // (len(BLEND) * RISKY))


def trend_blend_by_risk(closes: Grid) -> Grid:
    """The same authors' sizing: that share of looks times one over the kind's own swing (the spread
    of its last `OWN_SWING_SESSIONS` daily changes, today's included), out of the nine's summed
    one-overs, so all nine up is the whole account. Nothing before a whole swing; a stale price
    is refused."""
    held = np.zeros((len(closes), RISKY), dtype=np.int64)
    up = _looks_up(closes)
    for day in range(OWN_SWING_SESSIONS, len(closes)):
        window = closes[day - OWN_SWING_SESSIONS : day + 1, :RISKY].astype(np.float64)
        over = _one_over_swing(window, "trend blend by risk", "days", f"day {day}")
        held[day] = np.floor(FULL * up[day] * over / (len(BLEND) * over.sum()))
    return _padded(held)


def dual_momentum(closes: Grid, lag: int = DUAL) -> Grid:
    """Antonacci, 'Dual Momentum Investing' (2014): when US shares beat cash over 12 months, all of
    the better of US and other developed shares; else Treasuries (ours, for his aggregate)."""
    past, held = _past(closes, lag), np.zeros(closes.shape, dtype=np.int64)
    for day in np.flatnonzero((past > 0).all(axis=1)):
        gain = closes[day] / past[day]
        best = 0 if gain[0] >= gain[1] else 1
        held[day, best if gain[0] > gain[RISKY] else BONDS] = FULL
    return held


def asset_ranking(closes: Grid) -> Grid:
    """Faber, 'A Quantitative Approach to Tactical Asset Allocation' (2007), relative strength: the
    three risky kinds of best summed 3-, 6- and 12-month growth, a third each; ties, the first."""
    held = np.zeros(closes.shape, dtype=np.int64)
    pasts = [_past(closes, lag) for lag in RANK]
    for day in np.flatnonzero((pasts[-1] > 0).all(axis=1)):
        score = sum(closes[day, :RISKY] / past[day, :RISKY] for past in pasts)
        held[day, np.argsort(-score, kind="stable")[:3]] = FULL // 3
    return held


def ten_month_average(closes: Grid) -> Grid:
    """Faber (2007), timing: a risky kind is held, a ninth of the account, while its close is over
    its own average of the last 210 sessions, today's included; otherwise its share is cash."""
    total = np.vstack([np.zeros((1, KINDS), dtype=np.int64), np.cumsum(closes, axis=0)])
    day = np.arange(len(closes))
    up = (closes * AVERAGE > total[day + 1] - total[np.maximum(day + 1 - AVERAGE, 0)]) & (
        day >= AVERAGE - 1
    )[:, None]
    return _padded(up[:, :RISKY] * (FULL // RISKY))


def month_end_average(closes: Grid) -> Grid:
    """Faber (2007) on month-end closes: over the last 10, bought; under, sold."""
    held = np.zeros(closes.shape, dtype=np.int64)
    for month in range(9, len(closes)):
        total, now = closes[month - 9 : month + 1].sum(axis=0), closes[month] * 10
        kept = np.where(now == total, held[month - 1], 0)
        held[month, :RISKY] = np.where(now > total, FULL // RISKY, kept)[:RISKY]
    return held


def index_pullback(closes: Grid) -> Grid:
    """Connors and Alvarez, 'Short Term Trading Strategies That Work' (2008), US shares and funds:
    buy US shares (all) when over the 200-session average with Wilder's 2-session RSI under 5 (up
    moves G and down moves L, seeded on two changes, then halved in: 19 G < L); hold until over the
    5-session average. The book holds at the next session; the author's place was US."""
    held, holding, fund = np.zeros(closes.shape, dtype=np.int64), False, closes[:, 0]
    sides = np.maximum(np.diff(fund, prepend=fund[:1])[:, None] * [1.0, -1.0], 0)  #: up, down
    gains, falls = sides[1:3].mean(axis=0)
    for day in range(3, len(closes)):
        gains, falls = (np.array([gains, falls]) + sides[day]) / 2
        if day < AVERAGE_LONG - 1:
            continue
        over_long = fund[day] * AVERAGE_LONG > fund[day + 1 - AVERAGE_LONG : day + 1].sum()
        over_short = fund[day] * AVERAGE_SHORT > fund[day + 1 - AVERAGE_SHORT : day + 1].sum()
        holding = not over_short if holding else bool(over_long and 19 * gains < falls)
        held[day, 0] = FULL if holding else 0
    return held


def month_end_flow(closes: Grid, dates: Dates) -> Grid:
    """Our rule, motivated by month-end flows (Etula, Rinne, Suominen and Vaittinen, 'Dash for
    Cash', 2020, US shares, which shows month-end cash demand, not this rule): from the 25th, all
    of the Treasuries if shares beat them since the last close of the month before, all of the
    shares if they lagged, else cash. The month before must be given. The 25th is ours.
    """
    held, month, base = np.zeros(closes.shape, dtype=np.int64), dates.astype("datetime64[M]"), -1
    late = (dates - month).astype(np.int64) >= MONTH_END_FROM - 1
    for day in range(1, len(closes)):
        base = day - 1 if month[day] != month[day - 1] else base
        if base < 0 or not late[day]:
            continue
        shares, bonds = closes[day, 0] * closes[base, BONDS], closes[day, BONDS] * closes[base, 0]
        if shares != bonds:
            held[day, BONDS if shares > bonds else 0] = FULL
    return held


def _one_over_swing(
    window: NDArray[np.float64], rule: str, rows: str, at: str
) -> NDArray[np.float64]:
    """One over each kind's spread of changes down the `window`; a price that stood still on over
    half of them is stale and refused, naming the `rule`, the kind and where."""
    changes = window[1:] / window[:-1] - 1
    still = np.flatnonzero((changes == 0).mean(axis=0) > 0.5)
    if still.size:
        raise ValueError(f"{rule}: kind {still[0]} close unchanged on over half the {rows}, {at}")
    return np.asarray(1 / np.std(changes, axis=0), dtype=np.float64)


def risk_balanced(closes: Grid) -> Grid:
    """Asness, Frazzini and Pedersen, 'Leverage Aversion and Risk Parity' (2012), US and world
    shares, bonds and commodities, no borrowing: on month-end `closes`, each risky kind held in
    proportion to one over the standard deviation of its last 36 monthly changes, all in."""
    held = np.zeros(closes.shape, dtype=np.int64)
    for month in range(RISK_MONTHS, len(closes)):
        window = closes[month - RISK_MONTHS : month + 1, :RISKY].astype(np.float64)
        over = _one_over_swing(window, "risk balanced", "months", f"month end {month}")
        held[month, :RISKY] = np.floor(FULL * over / over.sum()).astype(np.int64)
    return held


def turn_of_month(closes: Grid, dates: Dates) -> Grid:
    """Lakonishok and Smidt, 'Are Seasonal Anomalies Real?' (1988), the Dow Jones: shares gain on
    the last session of a month and the first three of the next. A decision is held from the next
    close, so it looks two sessions ahead on the US calendar, which is known before any price."""
    days = dates.astype(date).tolist()
    ahead = venues.sessions("US", days[0].replace(day=1), days[-1] + timedelta(31))
    window = {
        d
        for i, d in enumerate(ahead[:-1])
        if i < 3 or d.month != ahead[i - 3].month or d.month != ahead[i + 1].month
    }
    held = np.zeros(closes.shape, dtype=np.int64)
    held[[ahead[bisect_right(ahead, d) + 1] in window for d in days], 0] = FULL
    return held


def _padded(risky: Grid) -> Grid:
    """The risky kinds' weights with the cash column held at nothing."""
    return np.hstack([risky, np.zeros((len(risky), 1), dtype=np.int64)]).astype(np.int64)


THE_FOUR: dict[str, Callable[[Grid], Grid]] = {
    "trend blend": trend_blend,
    "dual momentum": dual_momentum,
    "asset-class ranking": asset_ranking,
    "ten-month average": ten_month_average,
}

#: rules asked by name beside the eight, on the board by no card yet, and no trial of its count
RISK_SIZED: dict[str, Callable[[Grid], Grid]] = {"trend blend by risk": trend_blend_by_risk}

OTHER_FOUR: dict[str, Callable[[Grid, Dates], Grid]] = {
    "index pullback": lambda closes, _dates: index_pullback(closes),
    "month-end rebalancing flow": month_end_flow,
    "risk-balanced holding": lambda closes, dates: _at_month_ends(closes, dates, risk_balanced),
    "turn of the month": turn_of_month,
}

MONTHLY: dict[str, Callable[[Grid], Grid]] = {
    "dual momentum": lambda closes: dual_momentum(closes, 12),
    "ten-month average": month_end_average,
}

EIGHT: tuple[str, ...] = (*THE_FOUR, *OTHER_FOUR)  #: the one closed list


def trials(extra: tuple[str, ...] = ()) -> int:
    """Trials a run is picked from: the eight, plus each other one named, once."""
    return len(EIGHT) + len(set(extra) - set(EIGHT))


def _at_month_ends(given: Grid, dates: Dates, rule: Callable[[Grid], Grid] = lambda g: g) -> Grid:
    """Each day's decision as last taken at a month's last close; before the first, nothing. A
    monthly `rule` is asked on those closes. A month ends where the next row is in another; after
    the last row the US calendar says, so the rows stopping there never end a month."""
    end = dates[-1].astype(date)
    after = venues.sessions("US", end + timedelta(1), end + timedelta(14))[0]
    month = np.append(dates, np.datetime64(after)).astype("datetime64[M]")
    last = np.flatnonzero(month[1:] != month[:-1])
    taken = np.searchsorted(last, np.arange(len(dates)), side="right") - 1
    kept = np.vstack([np.zeros((1, given.shape[1]), dtype=np.int64), rule(given[last])])
    return np.asarray(kept[taken + 1], dtype=np.int64)


@dataclass(frozen=True, eq=False)
class Again:
    """How a rule is decided again (`judge_again`): on its first `cut` sessions alone; `searched`,
    every setting it was picked from with those beside it; and `at` one of them. What was read of
    it is kept in `said`, so a walk asked twice is walked once."""

    cut: Callable[[int], Grid]
    searched: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    at: Callable[[str], Grid] | None = None
    said: dict[str, Any] = field(default_factory=dict)


class Decided(NamedTuple):
    """One rule's decisions, a day by line, on the closes they were made on, and how it trades: at
    the decision's own close or a session later, at what price, and after how many sessions."""

    closes: Grid
    decided: Grid
    same_close: bool = False
    how: How | None = None
    warm: int = WARM_UP
    days: tuple[date, ...] = ()  #: told where they are not the days the board judges
    whole: Decided | None = None  #: the same rule over all its history, where it is judged on less
    again: Again | None = None  #: how it is decided again; none told: it cannot be
    read: Mapping[
        str, tuple[tuple[date, ...], list[float]]
    ] = {}  #: prices it is decided on, by name, in pence


REGISTERED: dict[str, Decided] = {}  #: the one rule being judged (`register`), by its name
ALL_HISTORY = " over its whole history"  #: a name's tail for that same rule's `whole`


def _whole_grids(name: str, rule: Decided) -> None:
    """Refused unless the closes are whole pence, and the decisions and any fills whole numbers on
    one grid with them, a fill for every line every day."""
    fills = None if rule.how is None else rule.how.fills
    closes = rule.closes
    if closes.ndim != 2 or closes.dtype != np.int64 or (closes < 1).any():
        raise ValueError(f"{name}: closes must be whole pence, a day by line: {closes.shape}")
    for what, grid in (("decisions", rule.decided), ("fills", fills)):
        if grid is not None and grid.shape != closes.shape:
            raise ValueError(f"{name}: its {what} are {grid.shape}, the closes {closes.shape}")
        if grid is not None and (grid.dtype != np.int64 or (grid < 0).any()):
            raise ValueError(f"{name}: its {what} must be whole and none under nothing")
    if fills is not None and (fills == 0).any():
        day, line = np.argwhere(fills == 0)[0]
        raise ValueError(f"{name}: no fill for line {line} on its day {day}")


def _sound(name: str, rule: Decided, dated: bool = False) -> Decided:
    """The rule on grids of its own that no later change reaches, or a refusal: its grids are whole,
    it does not decide at a close and trade earlier that day, it waits a session at least, and its
    days, told or asked for (`dated`), are one a close, rising."""
    _whole_grids(name, rule)
    how, days = rule.how, rule.days
    if how is not None and how.fills is not None:
        if rule.same_close:
            raise ValueError(f"{name}: decided at a close, it cannot trade that day at another")
        how = replace(how, fills=how.fills.copy())
    if rule.warm < 1:
        raise ValueError(f"{name}: no rule decides after {rule.warm} sessions")
    if (days or dated) and (len(days) != len(rule.closes) or list(days) != sorted(set(days))):
        raise ValueError(f"{name}: needs its sessions' own days, one a close, rising")
    return rule._replace(closes=rule.closes.copy(), decided=rule.decided.copy(), how=how)


def _one_rule(name: str, rule: Decided, whole: Decided) -> None:
    """Refused unless `whole` is the same rule over all its history: what is judged is its last
    days, on the same closes, decisions, fills and days, traded alike, its warm-up counted on."""
    before = max(len(whole.closes) - len(rule.closes), 0)
    ours, theirs = (
        (one.closes[at:], one.decided[at:], *astuple((one.how or How()).days(slice(at, None))))
        for one, at in ((rule, 0), (whole, before))
    )
    if (
        not all(np.array_equal(a, b) for a, b in zip(ours, theirs, strict=True))
        or rule.same_close != whole.same_close
        or rule.days != whole.days[before:]
        or whole.whole is not None
        or rule.warm != max(1, whole.warm - before)
    ):
        raise ValueError(f"{name}: its whole history is not the same rule over the days before")


def register(name: str, closes: Grid, decided: Grid, **trades: Any) -> None:
    """Keep one rule's decisions beside the closes they were made on, and how it `trades`
    (`Decided`'s own names); the rule asked before it is forgotten, so no answer outlives its own
    judging. The grid's last line is the cash fund, as the ten kinds' is: `Holdings.own_book` pays
    idle money its gain."""
    if name in THE_FOUR or name in RISK_SIZED:
        raise ValueError(f"{name}: one of the four decides for itself and is never registered")
    told = Decided(closes, decided, **trades)
    rule = _sound(name, told, dated=told.whole is not None)
    if rule.whole is not None:
        whole = _sound(name + ALL_HISTORY, rule.whole, dated=True)
        _one_rule(name, rule, whole)
        rule = rule._replace(whole=whole)
    REGISTERED.clear()
    REGISTERED[name] = rule
    if rule.whole is not None:
        REGISTERED[name + ALL_HISTORY] = rule.whole


def told_again(
    name: str, again: Again, read: Mapping[str, tuple[tuple[date, ...], list[float]]] | None = None
) -> None:
    """Say how the rule registered under this name is decided again, where its own file cannot, and
    the prices it `read` to decide, held or not."""
    REGISTERED[name] = REGISTERED[name]._replace(again=again, read=read or {})


def as_held(decided: Grid, same_close: bool = False) -> Grid:
    """What a book holds each day of these decisions: the day before's, the first day nothing, or
    that day's own where they trade at the `same_close`."""
    if same_close:
        return decided
    return np.vstack([np.zeros((1, decided.shape[1]), dtype=np.int64), decided[:-1]])


def on_its_days(name: str, days: tuple[date, ...]) -> None:
    """Refused when a registered rule that told its days is asked on others: its crashes are found
    by them."""
    rule = REGISTERED.get(name)
    if rule is not None and rule.days and rule.days != days:
        raise ValueError(f"{name}: decided on other days than the {len(days)} it is asked on")


def _registered(name: str, closes: Grid) -> Grid:
    """A registered rule's decisions on the closes it decided on, or on their first days alone (the
    walk asks year by year, and a decision reads no later day); any other closes are refused."""
    rule = REGISTERED[name]
    if not np.array_equal(rule.closes[: len(closes)], closes):
        raise ValueError(f"{name}: decided on other closes than the {closes.shape} it is asked on")
    return rule.decided[: len(closes)]


def held(name: str, closes: Grid, dates: Dates | None = None) -> Grid:
    """What the book holds each day: yesterday's decision (given `dates`, a month-end rule's last
    month-end decision; the first four's, its author's "at month ends" form), the first day nothing;
    a rule registered as trading at its own `same_close`, that day's. Without `dates` the first four
    decide daily until the board passes days (its own card). Refused unless `closes` are a
    registered rule's own, or whole pence of at least one session for each of the ten kinds, and,
    for the other four, `dates` are the sessions' own days, one each, rising."""
    own = REGISTERED.get(name)
    if own is None and (
        closes.ndim != 2
        or closes.shape[1] != KINDS
        or closes.dtype != np.int64
        or (closes < 1).any()
    ):
        raise ValueError(
            f"{name}: closes must be whole pence, one column a kind of {KINDS}: {closes.shape}"
        )
    if dates is not None and name in MONTHLY:
        decided = _at_month_ends(closes, dates, MONTHLY[name])
    elif name in THE_FOUR:
        decided = THE_FOUR[name](closes)
    elif name in RISK_SIZED:
        decided = RISK_SIZED[name](closes)
    elif own is not None:  #: a rule's own decisions, put here by the board (RB-351)
        decided = _registered(name, closes)
    elif (
        dates is None
        or dates.shape != (len(closes),)
        or dates.dtype != np.dtype("datetime64[D]")
        or (np.diff(dates).astype(np.int64) < 1).any()
    ):
        raise ValueError(f"{name}: needs the sessions' own days, one a close, rising")
    else:
        decided = OTHER_FOUR[name](closes, dates)
    if dates is not None and name in SOURCES and SOURCES[name].our_timing == MONTH_TURN:
        decided = _at_month_ends(decided, dates)
    return as_held(decided, own is not None and own.same_close)


ONE_BET_OVER = 0.6  #: days moving together by more than this are one bet


def _refuse_unequal_or_blank(gains: dict[str, NDArray[np.float64]]) -> None:
    """The first strategy whose days are not as many as the first's, or hold no figure, refused."""
    first = next(iter(gains.values()), None)
    for name, days in gains.items():
        if first is not None and days.shape != first.shape:
            raise ValueError(f"{name}: {days.shape} days, not {first.shape}")
        blank = np.flatnonzero(~np.isfinite(days))
        if blank.size:
            raise ValueError(f"{name}: day {blank[0]} has no figure")


def bets(gains: dict[str, NDArray[np.float64]]) -> int:
    """How many separate bets the strategies are: any two whose daily gains move together by more
    than `ONE_BET_OVER`, and any joined through a third, are one; one that never moves is its own.
    Refused, naming the strategy, when its days are not as many as the first's or a day (counted
    from 0) has no figure."""
    names = list(gains)
    _refuse_unequal_or_blank(gains)
    root = {name: name for name in names}

    def find(name: str) -> str:
        while root[name] != name:
            name = root[name]
        return name

    moving = [n for n in names if np.ptp(gains[n]) > 0]
    for i, one in enumerate(moving):
        for other in moving[i + 1 :]:
            if np.corrcoef(gains[one], gains[other])[0, 1] > ONE_BET_OVER:
                root[find(one)] = find(other)
    return len({find(name) for name in names})
