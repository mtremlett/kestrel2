"""judge_rung_walk - the walk-forward rung of the new ladder: each year after the tenth of a market
of settings taken on the years before it alone, the years joined passed only at the luck mark raised
by every setting tried. Its column is frozen in `sided()`."""

from __future__ import annotations

from statistics import NormalDist

import numpy as np

from lab import judge_book, judge_luck, judge_tries, judge_walk
from lab.judge_rung import BOOK_PENCE, Answer, Sided
from lab.judge_rung_luck import TOO_GOOD
from lab.worlds import SETTINGS, SettingsMarket

MONTH, MONTHS = 21, 12  #: sessions a bar (a month's close: the days' mean and error), bars a year
OWN_YEARS = 10  #: the first ten years are only ever chosen on; the rest are the walk's windows
SET = tuple(range(1, SETTINGS + 1))  #: setting n holds line n-1 whole
WALK_MARKS = (("mark", 3.16),)  #: the luck rung's own, over ten years not chosen on
MARK_YEARS = (
    10  #: the unchosen years `WALK_MARKS` is set for; the figure grows as the root of the years
)


def monthly(market: SettingsMarket) -> judge_walk.Grid:
    """A market of settings as closes: a line a setting, a month's close a bar, whole pence."""
    gains = market.gains[:, : market.gains.shape[1] // MONTH * MONTH]
    months = gains.reshape(len(gains), -1, MONTH).sum(axis=2)
    closes: judge_walk.Grid = np.round(1e6 * np.exp(np.cumsum(months, axis=1))).astype(np.int64).T
    return closes


def holds(closes: judge_walk.Grid, setting: int) -> judge_walk.Grid:
    """The walk's strategy: setting n holds the whole of line n-1, taken, from the first bar."""
    held = np.zeros(closes.shape, dtype=np.int64)
    held[:, setting - 1] = judge_book.TAKEN
    return held


def walked(market: SettingsMarket, settings: tuple[int, ...] = SET) -> judge_walk.Walk:
    """Each year after the tenth chosen on the years before it alone, by the walk that stands."""
    closes = monthly(market)
    windows = tuple(
        judge_walk.Window(f"y{y}", y * MONTHS, (y + 1) * MONTHS)
        for y in range(OWN_YEARS, len(closes) // MONTHS)
    )
    return judge_walk.walk(closes, holds, settings, windows, BOOK_PENCE, judge_book.Costs())


def mark_for(base: float, years: int, settings: tuple[int, ...]) -> float:
    """The walk's mark over `years` not chosen on: the base mark, which a true edge of the same
    size meets at `MARK_YEARS`, brought down as the root of the years it is shown (never moved by
    a result), and never under the mark raised by every setting tried."""
    tried = judge_tries.count([judge_tries.Try("setting", (("n", n),)) for n in settings])
    over_all = NormalDist().inv_cdf(1 - judge_tries.CHANCE / tried)
    return float(max(base * (MARK_YEARS / years) ** 0.5, over_all))


def fitted(
    market: SettingsMarket, marks: dict[str, float], settings: tuple[int, ...] = SET
) -> bool:
    """The walk-forward rung: the years not chosen on, joined, stand above nothing at the mark
    (set by the years shown, never under the figure that leaves 5% over every setting tried); a
    yearly Sharpe over `TOO_GOOD` is stopped; nothing chosen (one setting) is no proof, never a
    second one."""
    got = walked(market, settings)
    if not got.steps[0].picked:
        return False
    mark = mark_for(marks["mark"], len(got.steps), settings)
    read = judge_luck.read(got.joined, 0.0, len(got.steps), mark)
    r = got.joined.returns
    wild = float(r.std()) > 0 and float(r.mean() / r.std()) * MONTHS**0.5 > TOO_GOOD
    return isinstance(read, judge_luck.Read) and read.figure >= mark and not wild


def told(settings: tuple[int, ...]) -> str:
    """What the row says of a walk: with one setting nothing was chosen, so it is no proof."""
    return "" if len(settings) > 1 else " [walk: nothing was chosen, no proof]"


def sided() -> Sided:
    """This rung's column (none refused 99 in 100, a stretch passes 1 in 5: pilot 5000-5099 gave 0
    and 29) and the market it owns."""
    answers = {"none": Answer(False, 0.99, 200), "stretch": Answer(True, 0.2, 200)}
    return Sided("walk", (WALK_MARKS, answers), {"early": "walk"})
