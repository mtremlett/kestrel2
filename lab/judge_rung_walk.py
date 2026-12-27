"""judge_rung_walk - the walk-forward rung of the new ladder: each year after the fifth of a market
of settings taken on the years before it alone, the years joined passed only at the luck mark raised
by every setting tried. Placed after the alive rung, its column frozen in `placed()`, asked on its
own markets of settings; a strategy's holdings are walked at its one setting, which is no proof."""

from __future__ import annotations

import hashlib
import inspect
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from lab import judge_book, judge_luck, judge_rung_luck, judge_tries, judge_walk, rulebook, worlds
from lab.judge_holdings import Holdings
from lab.judge_kept import Store
from lab.judge_rung import BOOK_PENCE, Answer, Placed, Rung
from lab.judge_rung_luck import TOO_GOOD, too_good
from lab.worlds import SETTINGS, SWING, YEAR, SettingsMarket, World, settings_market

MONTH, MONTHS = 21, 12  #: sessions a bar (a month's close: the days' mean and error), bars a year
OWN_YEARS = 5  #: the first five years are only ever chosen on; the rest are the walk's windows
SET = tuple(range(1, SETTINGS + 1))  #: setting n holds line n-1 whole
NO_SETTINGS = {"planted strategy", "known answer"}  #: the books our own counts plant
PLANTED_YEARS, PLANTED_WORLDS = 25, 200  #: the planted count's years a market and markets an edge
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


def planted_market(seed: int, edge: float) -> SettingsMarket:
    """Ten settings over 25 years; settings 4 to 6 each pay a yearly Sharpe of `edge`."""
    mean = np.zeros((SETTINGS, PLANTED_YEARS * YEAR))
    mean[3:6] = edge
    noise = np.random.default_rng(seed).standard_normal(mean.shape)
    return SettingsMarket(SWING * (noise + mean / np.sqrt(YEAR)), (), (), None)


def planted_passes(store: Store, edge: float) -> int:
    """How many of the planted markets of one `edge` pass the rung, lived once for the code that
    made the count (this rung's and what it walks with) and the markets, and read back after."""
    reached = [sys.modules[__name__], judge_walk, judge_luck, judge_rung_luck, judge_book]
    reached += [judge_tries, worlds]
    code = np.__version__ + "".join(inspect.getsource(m) for m in reached)
    parts = {
        "kind": "walk-planted",
        "edge": repr(edge),
        "worlds": str(PLANTED_WORLDS),
        "code": hashlib.sha256(code.encode()).hexdigest(),
    }
    marks = dict(WALK_MARKS)

    def live() -> bytes:
        passed = sum(fitted(planted_market(s, edge), marks) for s in range(PLANTED_WORLDS))
        return str(passed).encode()

    return int(store.keep(parts, live).data)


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
        swing, prices = np.full(days, SWING), np.exp(np.cumsum(gains, axis=1))
        return World(returns=gains, swing=swing, falls=(), prices=prices)


def judged(world: World, marks: dict[str, float]) -> bool:
    """The rung as the door asks it: each line of the world a setting held whole, walked forward."""
    return fitted(SettingsMarket(world.returns, (), (), None), marks)


WALK = Rung("walk", WALK_MARKS, judged, {f"settings-{k}": Settings(k) for k in ("none", "stretch")})


def read(h: Holdings, marks: dict[str, float]) -> tuple[float | None, float]:
    """The years after the fifth of a strategy's one own book, idle money paid cash and cash taken
    off as the luck rung reads it, joined and read at the rung's mark; the figure (none if unread,
    or too few years) and the mark. Nothing is chosen at one setting, so no year starts afresh.
    Refused by name when a year's holdings change with days after it: they were decided on them."""
    years = len(h.closes) // YEAR
    if years <= OWN_YEARS:
        return None, marks["mark"]
    held = h.held()
    for end in range((OWN_YEARS + 1) * YEAR, years * YEAR + 1, YEAR):
        known = Holdings(h.name, h.closes[:end], h.days[:end]).held()
        if not np.array_equal(known, held[:end]):
            raise ValueError(f"{h.name}: holdings by day {end} are decided on later days")
    book, _ = h.own_book()
    part = slice(OWN_YEARS * YEAR, years * YEAR)
    joined = judge_book.Book(book.equity[part], book.returns[part])
    said = judge_luck.read(joined, 0.0, years - OWN_YEARS, marks["mark"])
    stopped = too_good(joined)  #: too good to be true: never a pass or a trial
    figure = said.figure if isinstance(said, judge_luck.Read) and not stopped else None
    return figure, marks["mark"]


def fixed(name: str) -> bool:
    """Whether a rule had one setting, so nothing was chosen: a faithful card's row, a catalogue row
    with no range of settings, or a planted book that has none. Any other name may be chosen on
    past years: walked."""
    rows = Path(__file__).with_name("cards").glob("*.toml")
    if name in NO_SETTINGS or name in {row.stem for row in rows}:
        return True
    spec = rulebook.specs().get(name)
    return spec is not None and not spec.ranges


def votes(figure: float | None, mark: float, chosen: bool) -> bool:
    """THE ONE ROUTE, a real rule's and a planted one's: the figure must reach the mark where a
    setting was `chosen`; where none was the walk does NOT APPLY (O723) and refuses nothing. No
    figure (too good, unread or too short) is refused either way."""
    return figure is not None and (figure >= mark or not chosen)


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """A rule's years not chosen on, joined, put to `votes`; one decided on later days raises."""
    figure, mark = read(h, marks)
    return votes(figure, mark, chosen=not fixed(h.name))


def placed() -> Placed:
    """This rung's column (none refused 99 in 100, a stretch passes 1 in 5: pilot 5000-5099 gave 0
    and 29, chosen then after ten years) and the markets it owns."""
    answers = {
        "settings-none": Answer(False, 0.99, 200),
        "settings-stretch": Answer(True, 0.2, 200),
    }
    owns = {"early": "walk", "settings-none": "walk"}
    return Placed(7, WALK, answers, owns, told(SET[:1]))
