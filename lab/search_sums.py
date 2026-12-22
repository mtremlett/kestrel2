"""search_sums - THE SUMS THE FROZEN STRATEGY LIST SHARES, EACH WRITTEN ONCE.

Every answer for a day is made from that day's close and those before it, so later days change no
earlier one, and a month's end is the exchange's (`desk.venues`), never the last row of the data.
A closes grid is whole pence, a day by the ten funds; a figure whose window is not full is nan."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray

from desk import venues
from lab.judge_book import FULL
from lab.judge_strategies import KINDS, Grid
from lab.universe_parts import BROAD
from lab.worlds import YEAR

Shares = NDArray[np.float64]  #: a day by fund, each the share of the account held, 0 to 1
FUND = {us: column for column, (us, _) in enumerate(BROAD.values())}  #: "VTI" -> its column
MONTH_ENDS_AVERAGED = 10
BRAKE_SWING, BRAKE_HALF_LIFE, BRAKE_FIRST = 0.10, 20, 126  #: R10: a year, sessions, daily changes
ROUNDING = 1e-6  #: of a basis point: what a float may fall short of the whole number it stands for


def month_ends(days: tuple[date, ...]) -> NDArray[np.bool_]:
    """Whether each day is its month's last New York session; a month's last session missing from
    inside the days is refused, never moved to another day."""
    ends = set()
    for year, month in sorted({(d.year, d.month) for d in days}):
        after = date(year + month // 12, month % 12 + 1, 1)
        ends.add(venues.sessions("US", date(year, month, 1), after - timedelta(1))[-1])
    if lost := sorted(e for e in ends - set(days) if days[0] < e < days[-1]):
        raise ValueError(f"the month's last session {lost[0]} is not among the days")
    return np.array([d in ends for d in days], dtype=np.bool_)


def monthly(days: tuple[date, ...], first: int, choose: Callable[[int], Shares]) -> Shares:
    """The shares `choose(day)` gives at each month end from day `first` (counted from 0, so the
    count of daily changes it needs), asked in order, each held to the next; nothing before."""
    held, now = np.zeros((len(days), KINDS)), np.zeros(KINDS)
    for day, ends in enumerate(month_ends(days)):
        now = choose(day) if ends and day >= first else now
        held[day] = now
    return held


def month_average(closes: Grid, days: tuple[date, ...]) -> Shares:
    """Each day, the mean of the latest ten month-end closes, a month end's own included."""
    out, ends = np.full(closes.shape, np.nan), np.flatnonzero(month_ends(days))
    for at in range(MONTH_ENDS_AVERAGED - 1, len(ends)):
        latest = ends[at + 1 - MONTH_ENDS_AVERAGED : at + 1]
        out[ends[at] :] = closes[latest].sum(axis=0) / MONTH_ENDS_AVERAGED
    return out


def gains(closes: Grid, sessions: int) -> Shares:
    """Each day's gain over the close `sessions` ago, 0.05 for five per cent."""
    out = np.full(closes.shape, np.nan)
    out[sessions:] = closes[sessions:] / closes[:-sessions] - 1
    return out


def covariance(moves: Shares, window: int) -> Shares:
    """Each day, the yearly covariance (n - 1) of the last `window` daily changes, `moves` being
    `gains(closes, 1)`: a day by fund by fund."""
    out = np.full((*moves.shape, moves.shape[1]), np.nan)
    for day in range(window, len(moves)):
        out[day] = np.cov(moves[day + 1 - window : day + 1], rowvar=False) * YEAR
    return out


def half_life(sessions: float) -> float:
    """The daily fade under which a change counts half after `sessions`."""
    return float(0.5 ** (1 / sessions))


def centre_of_mass(sessions: float) -> float:
    """The daily fade whose weights sit `sessions` back on average."""
    return sessions / (sessions + 1)


def fading(values: Shares, fade: float) -> Shares:
    """Each day, the average of the values so far, one `n` days old weighing `fade` to the n; the
    first row, a day with no change behind it, is never counted."""
    out, total, weight = np.full(values.shape, np.nan), np.zeros(values.shape[1:]), 0.0
    for day in range(1, len(values)):
        total, weight = total * fade + values[day], weight * fade + 1
        out[day] = total / weight
    return out


def _products(moves: Shares) -> Shares:
    """Each day's changes multiplied fund by fund."""
    return np.asarray(moves[:, :, None] * moves[:, None, :], dtype=np.float64)


def fading_covariance(moves: Shares, fade: float) -> Shares:
    """Each day, the yearly covariance of the changes so far about their own fading average."""
    return (fading(_products(moves), fade) - _products(fading(moves, fade))) * YEAR


def swings(covariances: Shares) -> Shares:
    """Each day, each fund's yearly swing from a covariance a day."""
    found = np.sqrt(np.maximum(np.diagonal(covariances, axis1=1, axis2=2), 0))
    return np.asarray(found, dtype=np.float64)


def mix_swing(shares: Shares, covariances: Shares) -> Shares:
    """Each day, the yearly swing of that day's shares held together, from a covariance a day."""
    found = np.sqrt(np.maximum(np.einsum("di,dij,dj->d", shares, covariances, shares), 0))
    return np.asarray(found, dtype=np.float64)


def braked(closes: Grid, shares: Shares) -> Shares:
    """R10: each day's shares times min(1, 10% / swing), the swing that of those same shares' daily
    gains so far, 20-day half-life, average taken as zero; nothing before its first look."""
    products = fading(_products(gains(closes, 1)), half_life(BRAKE_HALF_LIFE)) * YEAR
    swing = mix_swing(shares, products)
    cut = BRAKE_SWING / np.maximum(swing, BRAKE_SWING)
    cut[:BRAKE_FIRST] = 0
    return shares * cut[:, None]


def basis_points(shares: Shares) -> Grid:
    """The shares as the board holds them, rounded down to 0.01% of the account; refused with any
    not a figure, under nothing or in the cash fund, or a day placing over the whole account."""
    whole = shares.sum(axis=1)
    if not np.isfinite(shares).all() or (shares < 0).any() or shares[:, -1].any():
        raise ValueError("a share is no figure, under nothing or in the cash fund")
    if (whole * FULL > FULL + ROUNDING).any():
        raise ValueError(f"places {whole.max():.4%} of the account")
    return np.asarray(np.floor(shares * FULL + ROUNDING), dtype=np.int64)
