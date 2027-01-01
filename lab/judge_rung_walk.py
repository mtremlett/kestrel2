"""judge_rung_walk - the walk-forward rung of the new ladder: each year after the fifth of a market
of settings taken on the years before it alone, the years joined passed only at the one mark
`WALK_MARKS`, however many settings were tried (O860). Placed after the alive rung, its column
frozen in `placed()`, asked on its own markets of settings. A row with a range of settings has
each such year judged at the setting its own days before it would have chosen; a rule filed at one
setting is judged at that one, is told so, and nothing was chosen. Either is decided again on its
first days alone (`cut_days`), and one that answers otherwise had read a later day and is refused by
name (RB-1059)."""

from __future__ import annotations

import hashlib
import inspect
import sys
from dataclasses import dataclass
from typing import cast

import numpy as np

from lab import (
    card_rows,
    judge_book,
    judge_luck,
    judge_rung_luck,
    judge_strategies,
    judge_walk,
    rulebook,
    worlds,
)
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
    """The walk-forward rung: the years not chosen on, joined, stand above nothing at the
    rung's mark; a yearly Sharpe over `TOO_GOOD` is stopped; nothing chosen (one
    setting) is no proof, never a second one."""
    got = walked(market, settings)
    if not got.steps[0].picked:
        return False
    mark = marks["mark"]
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
    reached += [worlds]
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
    return "" if len(settings) > 1 else " [walk: of one setting nothing was chosen, no proof]"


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


CUTS, CUT_SEED = 20, 0  #: days drawn of either kind a rule is decided again up to, and the draw


def _again(h: Holdings) -> judge_strategies.Again | None:
    """How a strategy is decided again, where it was registered with one."""
    rule = judge_strategies.REGISTERED.get(h.name)
    return None if rule is None else rule.again


def catalogued_card(name: str) -> bool:
    """Whether a name is one of the faithful cards' rows."""
    return name in {row.stem for row in card_rows.CARDS.glob("*.toml")}


def catalogued(name: str) -> bool:
    """Whether a name is a faithful card's or a catalogue rule's: one the board decides again."""
    return catalogued_card(name) or name in rulebook.specs()


def cut_days(decided: judge_walk.Grid) -> list[int]:
    """The sessions a rule is decided again on the first of, after year five: `CUTS` of them all and
    as many that end on a day it changed what it holds, where alone a rare buyer's peek shows."""
    draw, first = np.random.default_rng(CUT_SEED), OWN_YEARS * YEAR + 1
    any_day = draw.integers(first, len(decided) + 1, CUTS)
    moved = first + np.flatnonzero((np.diff(decided[first - 2 :], axis=0) != 0).any(axis=1))
    return sorted({*any_day.tolist(), *draw.permutation(moved)[:CUTS].tolist()})


def peeks(h: Holdings) -> int | None:
    """The first of `cut_days` on whose sessions alone a strategy decides otherwise than it did with
    the later ones known, or None. The four decide on whatever closes they are given; a registered
    rule is asked through its `again`, and one registered with none cannot be decided again, so it
    is refused by name before any answer is kept (RB-1270). A planted book is asked as before."""
    rule, again = judge_strategies.REGISTERED.get(h.name), _again(h)
    if rule is not None and again is None and catalogued(h.name):
        raise ValueError(f"{h.name}: no way to decide it again, so it is not asked for peeking")
    if rule is not None and again is None:
        return None
    whole = h.held() if rule is None else rule.decided
    for day in cut_days(whole):
        known = again.cut(day) if again else Holdings(h.name, h.closes[:day], h.days[:day]).held()
        if not np.array_equal(known, whole[:day]):
            return day
    return None


def chosen(h: Holdings, again: judge_strategies.Again) -> judge_book.Book:
    """The book of a row that takes, each year after the fifth, the setting its own days before that
    year would have chosen: the one whose worst mean day, of its own and those beside it, is the
    best (the first on a tie). At an end of a range the mean of all the settings stands for the one
    not there: an end can win on a stretch, not as a peak alone. Each change is paid in the book."""
    if again.at is None:
        raise ValueError(f"{h.name}: {len(again.searched)} settings and no way to ask one")
    same, near = judge_strategies.REGISTERED[h.name].same_close, again.searched
    held = {n: judge_strategies.as_held(again.at(n), same) for n in near}
    gains = {name: h.own_book(grid)[0].returns for name, grid in held.items()}
    most, taken = max(map(len, near.values())), np.zeros_like(h.closes)
    for start in range(OWN_YEARS * YEAR, len(h.closes), YEAR):
        past = {name: float(days[:start].mean()) for name, days in gains.items()}
        ends = {n: [sum(past.values()) / len(past)] * (len(near[n]) < most) for n in near}
        worst = {n: min(past[n], *(past[m] for m in near[n]), *ends[n]) for n in near}
        year = slice(start if start > OWN_YEARS * YEAR else 0, start + YEAR)
        taken[year] = held[max(worst, key=worst.__getitem__)][year]
    return h.own_book(taken)[0]


def read(h: Holdings, marks: dict[str, float]) -> tuple[float | None, float]:
    """The years after the fifth of a strategy's own book, idle money paid cash and cash taken off
    as the luck rung reads it, joined and read at the rung's mark; the figure (none if unread, or
    too few years) and the mark, one for any number of settings. A row of settings is read at those
    each year's past would have `chosen`; a rule that is one of them, at its own, never another's.
    Refused by name when it decides otherwise on its first days alone: it `peeks`."""
    again, years = _again(h), len(h.closes) // YEAR
    if again is None:
        return _read(h, marks["mark"], years, None)
    near, mark = again.searched or (h.name,), marks["mark"]
    if (key := f"walk at {mark!r}") not in again.said:
        again.said[key] = _read(h, mark, years, None if h.name in near else again)
    return cast("tuple[float | None, float]", again.said[key])


def _read(
    h: Holdings, mark: float, years: int, again: judge_strategies.Again | None
) -> tuple[float | None, float]:
    """`read`, the mark settled and the settings, if any, to choose from."""
    if years <= OWN_YEARS:
        return None, mark
    if (day := peeks(h)) is not None:
        raise ValueError(f"{h.name}: holdings by day {day} are decided on later days")
    book = h.own_book()[0] if again is None else chosen(h, again)
    part = slice(OWN_YEARS * YEAR, years * YEAR)
    joined = judge_book.Book(book.equity[part], book.returns[part])
    said = judge_luck.read(joined, 0.0, years - OWN_YEARS, mark)
    figure = said.figure if isinstance(said, judge_luck.Read) and not too_good(joined) else None
    return figure, mark


def words(h: Holdings) -> str:
    """What the walk of one strategy was, for its row: what was chosen, and whether it was decided
    again on its first days alone."""
    again = _again(h)
    chose = "one setting, none chosen" if fixed(h.name) else "at its one setting, no other on file"
    if again and (near := again.searched):
        own = f"at its own setting, one of {len(near)} on file, none chosen"
        chose = own if h.name in near else f"chosen again each year from {len(near)} settings"
    asked = again is not None or h.name not in judge_strategies.REGISTERED
    return f"walk {chose}, " + ("asked for peeking" if asked else "not asked for peeking")


def fixed(name: str) -> bool:
    """Whether a rule had one setting, so nothing was chosen: a faithful card's row, a catalogue row
    with no range of settings, or a planted book that has none. Any other name may be chosen on
    past years: walked."""
    if name in NO_SETTINGS or catalogued_card(name):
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
