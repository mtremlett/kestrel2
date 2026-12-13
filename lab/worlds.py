"""worlds - the new ladder's simulator: a seed makes a world whose right answer is known (LAD-01).

Ten linked lines swing as real shares do (volatility that clusters, fat tails, the market's own
2008 and 2020 falls), twenty years of weekday sessions, in memory. One thing is planted, named in
`PLANTS`: the strategy holds line 0 in blocks of `BLOCK` sessions and is paid `Plant.sharpe` (a
yearly Sharpe of what it earns beyond the market's ride) only on days it holds; `Plant.beta` is
line 0's link to the market. The same seed gives the same world to the last price. `faults`
reads a batch of worlds against what a plant claims, by plain arithmetic, and names each miss.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import numpy.typing as npt

from desk.store import Bar

Floats = npt.NDArray[np.float64]
LINES, PER_YEAR, YEARS, BLOCK = 10, 261, 20, 20  #: lines, weekdays a year, its length, a hold
START, MARKET_DRIFT, SWING = date(2005, 1, 3), 0.07, 0.0095  #: a year's drift, a day's base swing
FALLS = ((date(2008, 9, 15), date(2009, 3, 9), 0.45), (date(2020, 2, 20), date(2020, 3, 23), 0.33))
YOUNG, DIED_FOR, GAP_SPAN, FALL_DAYS = 100, 5, 40, 20  #: sessions of a young line, years dead edge
EDGE_LINE, PENCE_DAY = 0, 2000  #: the strategy's line; the day one line is quoted a hundredfold


@dataclass(frozen=True)
class Plant:
    """One planted world: the yearly Sharpe of the strategy's edge, its link to the market, and a
    flaw ('' none): ride (holds always, no edge), died (no edge the last `DIED_FOR` years), ahead
    (paid the session before it can be had), copies (ten of line 0), pence, fall, young, gaps, dead
    (a line the strategy does not hold: a unit slip, a 70% fall, a short history, holes, an end)."""

    name: str
    sharpe: float
    beta: float = 0.3
    flaw: str = ""

    @property
    def passes(self) -> bool:
        """True where the strategy has an edge that can be had today, whatever its lines."""
        return self.sharpe > 0 and self.flaw not in ("died", "ahead")


PLANTS = (
    Plant("edge_1.0", 1.0),
    Plant("edge_0.7", 0.7),
    Plant("edge_0.4", 0.4),
    Plant("none", 0.0),
    Plant("ride", 0.0, 1.0, "ride"),
    Plant("died", 1.0, flaw="died"),
    Plant("ahead", 1.0, flaw="ahead"),
    Plant("copies", 0.7, flaw="copies"),
    Plant("pence", 0.0, flaw="pence"),
    Plant("fall", 0.0, flaw="fall"),
    Plant("young", 0.0, flaw="young"),
    Plant("gaps", 0.0, flaw="gaps"),
    Plant("dead", 0.0, flaw="dead"),
)


@dataclass(frozen=True)
class World:
    """A world: its days, the market's daily return, each line's (rows; nan where it has no
    session), the days the strategy holds line 0, and what was planted."""

    seed: int
    plant: Plant
    days: tuple[date, ...]
    market: Floats
    returns: Floats
    held: Floats

    def book(self) -> Floats:
        """The strategy's daily return: line 0 on the days it is held."""
        return np.asarray(self.held * self.returns[EDGE_LINE], dtype=np.float64)

    def alpha(self) -> Floats:
        """The book less the market's share of it: what the edge itself earns each day."""
        return np.asarray(
            self.held * (self.returns[EDGE_LINE] - self.plant.beta * self.market), dtype=np.float64
        )


def _days() -> tuple[date, ...]:
    out: list[date] = []
    day = START
    while len(out) < PER_YEAR * YEARS:
        out += [day] * (day.weekday() < 5)
        day += timedelta(days=1)
    return tuple(out)


def _market(rng: np.random.Generator, days: Sequence[date]) -> Floats:
    """The market's daily return: a clustering swing, fat tails, its two falls spread evenly."""
    n, shocks = len(days), rng.standard_normal(len(days))
    swing = np.empty(n)
    level = 0.0
    for t in range(n):
        level = 0.98 * level + 0.06 * shocks[t]
        swing[t] = SWING * np.exp(level)
    out = swing * rng.standard_t(4, n) / np.sqrt(2) + MARKET_DRIFT / PER_YEAR
    for first, last, fall in FALLS:
        inside = np.array([first <= d <= last for d in days])
        out = np.where(inside, out * 2 + (1 - fall) ** (1 / inside.sum()) - 1, out)
    return np.asarray(np.maximum(out, -0.5), dtype=np.float64)


def _strategy(rng: np.random.Generator, plant: Plant, market: Floats) -> tuple[Floats, Floats]:
    """Line 0's returns and the days it is held, the edge paid so its alpha's Sharpe is planted."""
    n = len(market)
    held = np.repeat(rng.random(n // BLOCK + 1) < 0.5, BLOCK)[:n].astype(float)
    held = np.ones(n) if plant.flaw == "ride" else held
    noise = 0.012 * rng.standard_t(4, n) / np.sqrt(2)
    paid = np.arange(n) < n - PER_YEAR * DIED_FOR if plant.flaw == "died" else np.ones(n, bool)
    sd = float(np.std(held[paid] * noise[paid]))
    pay = plant.sharpe * sd / np.sqrt(PER_YEAR) / max(float(np.mean(held[paid])), 1e-9)
    gain = pay * (held if plant.flaw != "ahead" else np.append(held[1:], 0.0)) * paid
    return plant.beta * market + noise + gain, held


def world(seed: int, plant: Plant) -> World:
    """The world a seed makes under a plant: the same seed, the same world, to the last price."""
    rng, days = np.random.default_rng(seed), _days()
    market = _market(rng, days)
    edge, held = _strategy(rng, plant, market)
    beta = 0.6 + 0.8 * np.arange(1, LINES) / (LINES - 1)
    own = (
        0.012 * (0.8 + 0.4 * rng.random((LINES - 1, 1))) * rng.standard_t(4, (LINES - 1, len(days)))
    )
    rows = np.vstack([edge, beta[:, None] * market + own / np.sqrt(2)])
    if plant.flaw == "copies":
        rows[:] = edge
    if plant.flaw == "fall":
        rows[2, 3000 : 3000 + FALL_DAYS] = 0.3 ** (1 / FALL_DAYS) - 1
    if plant.flaw == "young":
        rows[3, :-YOUNG] = np.nan
    if plant.flaw == "gaps":
        rows[4, 1000 : 1000 + GAP_SPAN] = np.nan
    if plant.flaw == "dead":
        rows[5, -PER_YEAR * 3 :] = np.nan
    return World(seed, plant, days, market, np.maximum(rows, -0.9), held)


def bars(made: World) -> dict[str, tuple[Bar, ...]]:
    """Each line's bars from its returns, a session a line lacks left out; the pence day's close a
    hundredfold. The open is the close before, the range its own move, the volume fixed."""
    out: dict[str, tuple[Bar, ...]] = {}
    for n, row in enumerate(made.returns):
        close, line = 100.0, []
        for t, move in enumerate(row):
            if np.isnan(move):
                continue
            was, close = close, close * (1 + move)
            shown = (
                close * 100 if made.plant.flaw == "pence" and n == 1 and t == PENCE_DAY else close
            )
            prices = (was, max(was, close) * 1.004, min(was, close) * 0.996, shown)
            o, h, lo, c = (Decimal(f"{x:.4f}") for x in prices)
            line.append(Bar(made.days[t], o, h, lo, c, 1_000_000))
        out[f"W{n}"] = tuple(line)
    return out


def _yearly(series: Floats) -> float:
    """A daily series' Sharpe as a yearly one."""
    return float(np.mean(series) / np.std(series) * np.sqrt(PER_YEAR))


def faults(worlds: Sequence[World], claim: Plant) -> list[str]:
    """What the worlds measure, on average, against what `claim` says was planted: the alpha's
    yearly Sharpe (the last five years apart where it died), line 0's beta, the market's swing."""
    cut = -PER_YEAR * DIED_FOR
    sharpe = np.mean(
        [_yearly(w.alpha()[:cut] if claim.flaw == "died" else w.alpha()) for w in worlds]
    )
    beta = np.mean([np.polyfit(w.market, w.returns[EDGE_LINE], 1)[0] for w in worlds])
    swing = np.mean([np.std(w.market) * np.sqrt(PER_YEAR) for w in worlds])
    found = {
        "sharpe": (sharpe, claim.sharpe, 0.08),
        "beta": (beta, claim.beta, 0.05),
        "swing": (swing, 0.18, 0.04),
    }
    return [
        f"{k}: planted {want}, measured {got:.3f}"
        for k, (got, want, near) in found.items()
        if abs(got - want) > near
    ]
