"""worlds - THE WORLD MAKER: one seed makes one market in memory: ten linked lines,
20 years, two falls (2008, 2020), ONE planted answer: an edge, none, or only the market's ride."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray

from lab.judge_inputs import NO_JUMP

LINES, SESSIONS, YEAR = 10, 20 * 252, 252  #: lines, sessions (2006-2025), a year's sessions
SWING, LINK, RIDE = 0.01, 0.5, 0.4  #: a calm day's swing, the lines' link, the ride's Sharpe
BROKEN = ("pence", "fall", "died")  #: a day in pence, a true 70% fall, a line that died
HISTORY = ("young", "missing", "short", "late", "holed")
#: a line six months old; five sessions one line lacks; the market's last, first, a middle one
MENDED = ("adjusted",)  #: a line offered on adjusted prices, though the figure is of traded ones
UNIT_FAULTS = ("turn", "recorded", *(f"split-{n}" for n in (2, 3, 4, 5, 10)))
#: line 5: pence for good; a 3-for-1 split on record; five splits nobody recorded
FALSE = ("dead", "early", "copies", "rare")
#: an edge that turned to a loss 5 years ago; one paid the day before it can be had; ten copies
#: of one line; small steady gains (98 days in 100) with a rare large loss and no edge at all
FALSE_EDGE, DEAD = 2.0, 15 * YEAR  #: the yearly Sharpe a false edge pays, and the session it dies
DEAD_SINCE = -0.7  #: the yearly Sharpe the dead edge pays from then on, a loss
LAST_YEAR = 2025  #: the calendar year of a market's last session, however many years it has
RARE_GAIN, RARE_LOSS, RARE_ODDS = 0.2, 9.8, 0.02  #: gain x 98 days = loss x 2: the mean is nothing
SETTINGS, SETTING_KINDS = 10, ("none", "stretch", "change")  #: settings a market gives; its ways
SETTING_EDGE, CHANGED_EDGE = (
    0.8,
    2.0,
)  #: yearly Sharpe a stretch of settings pays; the changing best
RISE_AT = 2 * YEAR  #: the first session a strategy judges a line, once a rise has stood before it
SIDE_SWING = 0.5  #: a linked strategy's own daily noise, times the usual swing
YOUNG = 126  #: sessions of a young line's history
CRASH_AT, CRASH_DAYS = 8 * YEAR, 10  #: a planted crash's first session and length
GAP_AT, LATE_AT = (
    12 * YEAR,
    CRASH_AT + 3 * YEAR,
)  #: the night of a planted gap; a late strategy's first
FALLS = ((2 * YEAR + 170, 120, 3.0, -0.0065), (14 * YEAR + 35, 23, 4.0, -0.025))


@dataclass(frozen=True)
class Plant:
    """The one thing planted: an edge's yearly Sharpe, or None; `ride` plants the market's rise."""

    edge: float | None
    ride: bool = False
    fault: str | None = None  #: one of the fault tuples above, alone in a market that has no edge
    years: int = 20  #: the market's years (a fault's days are placed in the twenty)
    swings: float = 1.0  #: the usual size of every day's move, times this
    cash: float = 0.0  #: a yearly rate paid every day to every line, simply spread over the year

    def __post_init__(self) -> None:
        """One thing only: an edge, the ride or a fault together would plant two."""
        if (
            self.years < 1
            or not math.isfinite(self.swings * self.cash)
            or self.swings <= 0
            or (self.fault is not None and self.years != 20)
        ):
            raise ValueError(f"a market of {self.years} years, swings x{self.swings}, {self.fault}")
        if self.edge and self.ride:
            raise ValueError("a world plants an edge or the ride, never both")
        if self.fault is not None and (
            self.edge
            or self.ride
            or self.fault not in BROKEN + HISTORY + MENDED + UNIT_FAULTS + FALSE
        ):
            raise ValueError(
                f"a fault is one of {BROKEN + HISTORY + MENDED + UNIT_FAULTS + FALSE}, "
                f"alone in its market: {self.fault!r}"
            )


@dataclass(frozen=True)
class World:
    """Ten lines' daily moves (log) and prices, each session's swing, and each fall's sessions."""

    returns: NDArray[np.float64]
    swing: NDArray[np.float64]
    falls: tuple[tuple[int, int], ...]
    prices: NDArray[np.float64]
    splits: tuple[tuple[int, int, int], ...] = ()  #: (line, session, shares for one) on record
    adjusted: tuple[int, ...] = ()  #: the lines whose prices are adjusted, not what traded
    confirmed: tuple[tuple[int, int, float], ...] = ()  #: (line, session, close) of a true jump


def _unit_fault(fault: str | None, line: NDArray[np.float64]) -> None:
    """Line 5 from its quiet day on: in pence for good, or a split (3 for 1 when on record)."""
    if fault == "turn":
        line *= 100
    elif fault == "recorded":
        line /= 3
    elif fault in UNIT_FAULTS:
        line /= int(fault.split("-")[1])


def _paid(
    z: NDArray[np.float64], edge: float, last: int, early: bool = False, first: int = 1
) -> None:
    """A yesterday-sign rule's Sharpe added to each line's moves from session `first` up to `last`;
    `early` pays it into yesterday's move instead, from tomorrow's sign (a price used before it
    exists)."""
    for t in range(max(1, first), last):
        if early:
            z[:, t - 1] += edge / np.sqrt(YEAR) * np.sign(z[:, t])
        else:
            z[:, t] += edge / np.sqrt(YEAR) * np.sign(z[:, t - 1])


def _false(z: NDArray[np.float64], fault: str | None, rng: np.random.Generator) -> None:
    """The four false edges: each rewrites the lines' draws as its own fault."""
    if fault in ("dead", "early"):
        _paid(z, FALSE_EDGE, DEAD if fault == "dead" else SESSIONS, fault == "early")
    if fault == "dead":
        _paid(z, DEAD_SINCE, SESSIONS, first=DEAD)
    if fault == "copies":  #: one line ten times over
        z[:] = z[0]
    if fault == "rare":
        z[:] = np.where(rng.random(z.shape) < RARE_ODDS, -RARE_LOSS, RARE_GAIN)


def _true_jumps(
    moves: NDArray[np.float64], prices: NDArray[np.float64]
) -> tuple[tuple[int, int, float], ...]:
    """The maker's own moves in a fall large enough to be asked about, each with its close: what the
    desk's record of a real fund's true moves holds."""
    jumped = np.abs(moves) > math.log(NO_JUMP)
    fell = (t for f, n, *_ in FALLS for t in range(f, f + n) if t < moves.shape[1])
    return tuple((i, t, float(prices[i, t])) for t in fell for i in np.flatnonzero(jumped[:, t]))


def make(seed: int, plant: Plant) -> World:
    """The market of one seed: a day's move is its swing times a draw shared by the lines (`LINK`
    of its variance) and one of its own; an edge adds a yesterday-sign rule's Sharpe."""
    rng = np.random.default_rng(seed)
    days = plant.years * YEAR
    swing, drift = np.full(days, SWING), np.zeros(days)
    shared = rng.standard_normal(days)
    for first, length, times, daily in FALLS:  #: a fall's lines sum to its drift whatever the seed
        if first + length > days:
            continue
        swing[first : first + length], drift[first : first + length] = SWING * times, daily
        shared[first : first + length] -= shared[first : first + length].mean()
    z = np.sqrt(LINK) * shared + np.sqrt(1 - LINK) * rng.standard_normal((LINES, days))
    z += (RIDE if plant.ride else 0) / np.sqrt(YEAR)
    _paid(z, plant.edge or 0.0, days if plant.edge else 0)
    _false(z, plant.fault, rng)
    swing, drift = swing * plant.swings, drift * plant.swings
    moves = z * swing + drift + plant.cash / YEAR
    if plant.fault == "fall":  #: line 4 loses 70% in five calm sessions, a true move
        moves[4, 6 * YEAR : 6 * YEAR + 5] += np.log(0.3) / 5
    if plant.fault == "died":  #: line 7 stops for good: no move, the last price held
        moves[7, 15 * YEAR :] = 0.0
    if plant.fault in UNIT_FAULTS:  #: a quiet day for line 5, so its move is exactly the unit's own
        moves[5, 9 * YEAR] = 0.0
    prices = 100 * np.exp(np.cumsum(moves, axis=1))
    if plant.fault == "pence":  #: line 2 is quoted in pence for one day among pounds
        prices[2, 8 * YEAR] *= 100
    _unit_fault(plant.fault, prices[5, 9 * YEAR :])
    gaps = {  #: each history fault leaves prices out (NaN) where it is planted
        "young": (slice(3, 4), slice(0, SESSIONS - YOUNG)),
        "missing": (slice(5, 6), slice(10 * YEAR, 10 * YEAR + 5)),
        "short": (slice(None), slice(SESSIONS - 1, None)),
        "late": (slice(None), slice(0, 1)),
        "holed": (slice(None), slice(12 * YEAR, 12 * YEAR + 1)),
    }
    if plant.fault in gaps:
        prices[gaps[plant.fault]] = np.nan
    on_record = ((5, 9 * YEAR, 3),) * (plant.fault == "recorded")
    mended = (8,) * (plant.fault == "adjusted")
    return World(
        moves,
        swing,
        tuple((f, f + n) for f, n, *_ in FALLS if f + n <= days),
        prices,
        on_record,
        mended,
        _true_jumps(moves, prices),
    )


@dataclass(frozen=True)
class SettingsMarket:
    """Ten settings' own daily gains, and the settings that were paid before and after `change`."""

    gains: NDArray[np.float64]
    before: tuple[int, ...]
    after: tuple[int, ...]
    change: int | None = None  #: the session the best setting changes at, when it does


def settings_market(seed: int, kind: str) -> SettingsMarket:
    """Ten settings' daily gains of one seed, never a line of `make`: 'none' pays no setting;
    'stretch' pays settings 3 to 5 `SETTING_EDGE` all through; 'change' pays setting 2
    `CHANGED_EDGE` to half-way and setting 7 after it."""
    if kind not in SETTING_KINDS:
        raise ValueError(f"a market of settings is one of {SETTING_KINDS}, not {kind!r}")
    mean = np.zeros((SETTINGS, SESSIONS))
    cut = SESSIONS // 2 if kind == "change" else None
    before: tuple[int, ...] = () if kind == "none" else (3, 4, 5)
    after = before
    if cut is not None:
        before, after = (2,), (7,)
    if kind == "stretch":
        mean[3:6] = SETTING_EDGE
    if cut is not None:
        mean[2, :cut], mean[7, cut:] = CHANGED_EDGE, CHANGED_EDGE
    noise = np.random.default_rng(seed).standard_normal((SETTINGS, SESSIONS))
    return SettingsMarket(SWING * (noise + mean / np.sqrt(YEAR)), before, after, cut)


@dataclass(frozen=True)
class StrategyMarket:
    """A planted strategy's daily book beside the market's, and the lines (one rising or falling
    before it joins, from session `first`)."""

    market: NDArray[np.float64]
    book: NDArray[np.float64]
    lines: NDArray[np.float64]
    first: int = RISE_AT


def strategy_market(
    seed: int, link: float | None, edge: float | None = None, rise: float | None = None
) -> StrategyMarket:
    """The ride-planted market of `seed` and a strategy of it: `link` times the market's day and
    noise of its own, so it earns `link` of the ride; None holds its own lines, the market itself;
    `edge` adds a true yesterday-sign gain of that yearly Sharpe; `rise` (+0.5 = up half, -0.4 =
    down 40%) sets line 3 to that, all of it before session `RISE_AT`, its first judged day."""
    if link is None and edge:
        raise ValueError("a strategy that holds its own lines has no edge of its own to plant")
    lines = make(seed, Plant(None, ride=True)).returns.copy()
    days = lines.shape[1]
    if rise is not None:
        lines[3, :RISE_AT] += (math.log1p(rise) - lines[3, :RISE_AT].sum()) / RISE_AT
    market = lines.mean(axis=0)
    own = np.random.default_rng([seed, 1]).standard_normal((1, days))
    _paid(own, edge or 0.0, days if edge else 0)
    book = market if link is None else link * market + SIDE_SWING * SWING * own[0]
    return StrategyMarket(market, book, lines)


@dataclass(frozen=True)
class CrashMarket:
    """A planted strategy's daily book (log moves), its crash (first, last session), the session it
    began trading, and the night of its gap when asked for."""

    book: NDArray[np.float64]
    crash: tuple[int, int]
    trading_from: int
    gap_night: int | None


def crash_market(
    seed: int, cost: float, gap: float | None = None, late: bool = False
) -> CrashMarket:
    """The held market of `seed` as a book that falls `cost` of the capital it was given across
    `CRASH_DAYS` sessions from `CRASH_AT` (the worst fall from the close before it); `gap` loses
    that share of the account in the one night `GAP_AT`; `late` holds nothing until `LATE_AT`, after
    the crash, so the crash costs it nothing. Its own door: every other market is unchanged."""
    book = strategy_market(seed, None).book.copy()
    before = float(np.exp(book[:CRASH_AT].sum()))
    if not 0 < cost < before or (gap is not None and not 0 < gap < 1):
        raise ValueError(f"a crash of {cost} on an account of {before:.3f}, a gap of {gap}")
    book[CRASH_AT : CRASH_AT + CRASH_DAYS] = math.log1p(-cost / before) / CRASH_DAYS
    if gap is not None:
        book[GAP_AT] = math.log1p(-gap)
    if late:
        book[:LATE_AT] = 0.0
    return CrashMarket(
        book,
        (CRASH_AT, CRASH_AT + CRASH_DAYS - 1),
        LATE_AT if late else 0,
        GAP_AT * (gap is not None) or None,
    )


def dates(sessions: int) -> tuple[date, ...]:
    """Each session's calendar day: `YEAR` sessions a year spread from 1 January to 31 December,
    the last year `LAST_YEAR`, so a market of whole years holds whole calendar years."""
    first = LAST_YEAR - math.ceil(sessions / YEAR) + 1
    shift = math.ceil(sessions / YEAR) * YEAR - sessions  #: a part year is its first one's end
    return tuple(
        date(first + (t + shift) // YEAR, 1, 1)
        + timedelta(days=((t + shift) % YEAR) * 364 // (YEAR - 1))
        for t in range(sessions)
    )
