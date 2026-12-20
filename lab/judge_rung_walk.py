"""judge_rung_walk - the walk-forward rung of the new ladder: each year after the fifth of a market
of settings taken on the years before it alone, the years joined passed only at the luck mark raised
by every setting tried. Placed sixth, its column frozen in `placed()`, asked on its own
markets of settings."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from lab import judge_book, judge_luck, judge_tries, judge_walk
from lab.judge_rung import BOOK_PENCE, Answer, Placed, Rung
from lab.judge_rung_luck import TOO_GOOD
from lab.worlds import SETTINGS, SWING, SettingsMarket, World, settings_market

MONTH, MONTHS = 21, 12  #: sessions a bar (a month's close: the days' mean and error), bars a year
OWN_YEARS = 5  #: the first five years are only ever chosen on; the rest are the walk's windows
SET = tuple(range(1, SETTINGS + 1))  #: setting n holds line n-1 whole
WALK_MARKS = (("mark", 3.16),)  #: the luck rung's own, over the years not chosen on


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
    """Each year after the fifth chosen on the years before it alone, by the walk that stands."""
    closes = monthly(market)
    windows = tuple(
        judge_walk.Window(f"y{y}", y * MONTHS, (y + 1) * MONTHS)
        for y in range(OWN_YEARS, len(closes) // MONTHS)
    )
    return judge_walk.walk(closes, holds, settings, windows, BOOK_PENCE, judge_book.Costs())


def fitted(
    market: SettingsMarket, marks: dict[str, float], settings: tuple[int, ...] = SET
) -> bool:
    """The walk-forward rung: the years not chosen on, joined, stand above nothing at the mark
    (raised by every setting tried, one try each, never under the rung's own); a yearly Sharpe over
    `TOO_GOOD` is stopped; nothing chosen (one setting) is no proof, never a second one."""
    got = walked(market, settings)
    if not got.steps[0].picked:
        return False
    tries = [judge_tries.Try("setting", (("n", s),)) for s in settings]
    mark = max(marks["mark"], judge_tries.mark(judge_tries.count(tries)))
    read = judge_luck.read(got.joined, 0.0, len(got.steps), mark)
    r = got.joined.returns
    wild = float(r.std()) > 0 and float(r.mean() / r.std()) * MONTHS**0.5 > TOO_GOOD
    return isinstance(read, judge_luck.Read) and read.figure >= mark and not wild


def told(settings: tuple[int, ...]) -> str:
    """What the row says of a walk: with one setting nothing was chosen, so it is no proof."""
    return "" if len(settings) > 1 else " [walk: nothing was chosen, no proof]"


@dataclass(frozen=True)
class Settings:
    """The rung's own planted market of one kind of settings, as a world of ten lines (line n-1 the
    gains of setting n): the door asks it by seed."""

    kind: str

    def __call__(self, seed: int) -> World:
        """The seed's market of settings, each setting a line."""
        gains = settings_market(seed, self.kind).gains
        days = gains.shape[1]
        return World(gains, np.full(days, SWING), (), np.exp(np.cumsum(gains, axis=1)))


def judged(world: World, marks: dict[str, float]) -> bool:
    """The rung as the door asks it: each line of the world a setting held whole, walked forward."""
    return fitted(SettingsMarket(world.returns, (), (), None), marks)


WALK = Rung("walk", WALK_MARKS, judged, {f"settings-{k}": Settings(k) for k in ("none", "stretch")})


def placed() -> Placed:
    """This rung's column (none refused 99 in 100, a stretch passes 1 in 5: pilot 5000-5099 gave 0
    and 29, chosen then after ten years) and the markets it owns."""
    answers = {
        "settings-none": Answer(False, 0.99, 200),
        "settings-stretch": Answer(True, 0.2, 200),
    }
    return Placed(6, WALK, answers, {"early": "walk", "settings-none": "walk"})
