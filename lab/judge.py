"""judge - THE NEW LADDER'S DOOR, `python -m lab.judge`: a table, a row a planted market, a column
a rung, says what each rung must answer; a column is filled, its marks frozen, before its rung is
written. No real prices start while an answer is empty or wrong."""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import date
from typing import NamedTuple

import numpy as np

from lab import (
    judge_book,
    judge_costs,
    judge_inputs,
    judge_luck,
    judge_tries,
    judge_walk,
    judge_years,
)
from lab.worlds import (
    BROKEN,
    FALSE,
    HISTORY,
    MENDED,
    SETTINGS,
    YEAR,
    Plant,
    SettingsMarket,
    World,
    dates,
    make,
)

PLANTED = {f"edge-{e}": Plant(e) for e in (1.0, 0.7, 0.4)}  #: and none, and only the ride
PLANTED |= {"none": Plant(None), "ride": Plant(None, ride=True)}
PLANTED |= {
    f: Plant(None, fault=f) for f in BROKEN + HISTORY + MENDED + FALSE
}  #: and one fault a market, each its own row


class Answer(NamedTuple):
    """A rung must pass (or refuse) a planted market on `rate` of `markets` seeds."""

    passes: bool
    rate: float
    markets: int


class Rung(NamedTuple):
    """A rung: its name, its marks and what it says of a market (True: passes it)."""

    name: str
    marks: tuple[tuple[str, float], ...]
    judge: Callable[[World, dict[str, float]], bool]
    asked: dict[str, Plant] | None = None  #: the markets it is asked, none given: every planted one


Column = tuple[tuple[tuple[str, float], ...], dict[str, Answer]]  #: frozen marks, each answer


def must_pass(rung: str, world: str) -> bool:
    """A rung passes every planted market but the one it owns, which it alone must refuse."""
    return OWNER.get(world) != rung


def faults(rung: Rung, col: Column | None) -> list[str]:
    """Why a rung's column is not right: empty, marks moved, a world unanswered or wrong."""
    if col is None or not col[1]:
        return [f"{rung.name}: column empty"]
    out = [f"{rung.name}: marks moved from {col[0]}"] * (rung.marks != col[0])
    for world, plant in (rung.asked or PLANTED).items():
        a = col[1].get(world)
        if (
            a is None
            or not (0 < a.rate <= 1 and a.markets >= 3)
            or a.passes != must_pass(rung.name, world)
        ):
            out.append(f"{rung.name}: no usable answer for {world}")  #: its own market is refused
            continue
        ok = sum(
            rung.judge(market(s, plant), dict(rung.marks)) == a.passes for s in range(a.markets)
        )
        if ok / a.markets < a.rate:
            out.append(f"{rung.name}: {world} must {'pass' if a.passes else 'refuse'} {a.rate}")
    return out


def go(rungs: tuple[Rung, ...], table: dict[str, Column], real: Callable[[], object]) -> object:
    """Start a set of real prices only with every planted answer right; else name each fault."""
    found = [f for r in rungs for f in faults(r, table.get(r.name))] + ["no rung"] * (not rungs)
    if found:
        raise ValueError("door shut: " + "; ".join(found))  #: each fault names rung and market
    return real()


READER: Callable[..., judge_inputs.Refusal | None] = judge_inputs.refusal  #: the units reader


def read_units(world: World) -> judge_inputs.Reading:
    """The command's first question, of every line: is it one unit? A refused line is named with
    its day and both prices, and the other lines go on."""
    days = [f"s{t:05d}" for t in range(world.prices.shape[1])]
    fit: list[str] = []
    left: list[judge_inputs.Left] = []
    for i, closes in enumerate(world.prices):
        on_record = {days[t]: n for line, t, n in world.splits if line == i}
        got = READER(days, closes.tolist(), on_record)
        if got is None:
            fit.append(f"line-{i}")
        else:
            left.append(judge_inputs.Left(f"line-{i}", str(got)))
    return judge_inputs.Reading(tuple(fit), tuple(left))


FIRST_JUDGED = f"s{YEAR + 1:05d}"  #: a year of sessions before it, though a market lacks its first


def read_histories(world: World) -> judge_inputs.Reading:
    """The command's second question, of every line: is its history there, on traded prices? A line
    too young, holed or adjusted is named and counted, never a fault; the others go on."""
    held = ~np.isnan(world.prices)
    sessions = [f"s{t:05d}" for t in np.flatnonzero(held.any(axis=0))]
    lines = {
        f"line-{i}": (
            judge_inputs.Basis.ADJUSTED if i in world.adjusted else judge_inputs.Basis.TRADED,
            [f"s{t:05d}" for t in np.flatnonzero(row)],
        )
        for i, row in enumerate(held)
    }
    return judge_inputs.read_lines(lines, sessions, FIRST_JUDGED, judge_inputs.Basis.TRADED)


def market(seed: int, plant: Plant) -> World:
    """A planted market as the command hands it to a rung: each line the units or the histories
    reader refuses is left out, and the other lines go on; a split on record is mended in the days
    before it."""
    return mend(make(seed, plant))


def mend(world: World) -> World:
    """A market, planted or real, as a rung is handed it: the readers' refusals left out."""
    left = read_units(world).left + read_histories(world).left
    out = {int(x.line.split("-")[1]) for x in left}
    keep = [i for i in range(world.prices.shape[0]) if i not in out]
    prices = world.prices.copy()
    for line, t, n in world.splits:  #: a recorded split mends the days before it
        prices[line, :t] /= n
    return replace(world, returns=world.returns[keep], prices=prices[keep])


def standing(rungs: tuple[Rung, ...], table: dict[str, Column]) -> tuple[Rung, ...]:
    """The rungs whose answers are all right: the ones that stand and may judge a strategy."""
    return tuple(r for r in rungs if not faults(r, table.get(r.name)))


def show(
    name: str, rungs: tuple[Rung, ...], table: dict[str, Column], run: Callable[[Rung], bool]
) -> str:
    """A strategy's row: each rung whose answers are all right, its answer and reason (its marks)
    as the rung itself gave it; the rest counted. A pass is read only with no rung to come."""
    return row(name, rungs, standing(rungs, table), run)


def row(
    name: str, rungs: tuple[Rung, ...], up: tuple[Rung, ...], run: Callable[[Rung], bool]
) -> str:
    """A strategy's row from the rungs already found standing, so a board checks them once."""
    open_ = [(r, run(r)) for r in up]
    cells = "; ".join(
        f"{r.name} {'yes' if got else 'no'} ({', '.join(f'{k} {v}' for k, v in r.marks)})"
        + WEAK_SAID.get(r.name, "")
        for r, got in open_
    )
    to_come = len((set(OWNER.values()) | {r.name for r in rungs}) - {r.name for r, _ in open_})
    every = open_ and to_come == 0 and all(got for _, got in open_)
    done = "passes every rung" if every else "no verdict yet"
    return f"{name}: {cells}; {to_come} rungs still to come; {done}"


OWNER = {"none": "chance", "ride": "market", "pence": "command", "fall": "stress", "died": "alive"}
OWNER |= dict(young="command", missing="command", adjusted="command")
OWNER |= dict(short="span", late="span", holed="span")
OWNER |= dict(dead="years", early="walk", copies="luck", rare="survival")
OWNER |= {"costs-1.5": "costs"}  #: an edge of one and a half times its costs, thinner than twice
#: the one rung that must refuse each planted market (a pence line: the command, before any rung)
Board = dict[str, dict[str, tuple[int, int]]]  #: rung -> market -> (seeds right, seeds tried)


def right(rung: Rung, world: str, seed: int) -> bool:
    """One rung, one planted market, one seed: right when it refuses what it owns, else passes."""
    plant = (rung.asked or PLANTED)[world]
    return rung.judge(market(seed, plant), dict(rung.marks)) == must_pass(rung.name, world)


def board(rungs: tuple[Rung, ...], seeds: int = 3) -> Board:
    """Each rung on each planted market: right when it refuses a market it owns, passes the rest.
    A market refused by a rung that does not own it is wrong, whatever the reason."""
    return {
        r.name: {
            w: (sum(right(r, w, s) for s in range(seeds)), seeds) for w in (r.asked or PLANTED)
        }
        for r in rungs
    }


class Wrong(NamedTuple):
    """One wrong answer: the rung, the planted market and the seed that lives it again."""

    rung: str
    world: str
    seed: int


class Night(NamedTuple):
    """A night: markets planned and judged, wrong answers, right count by rung and market."""

    planned: int
    judged: int
    wrong: tuple[Wrong, ...]
    tally: Board

    @property
    def green(self) -> bool:
        """Green only when something was planned, every market was judged and none was wrong."""
        return 0 < self.planned == self.judged and not self.wrong


def seeds_of(day: date, count: int) -> range:
    """The seeds of one night: a thousand a day, none repeated."""
    if not 0 < count <= 1000:
        raise ValueError(f"a night draws 1 to 1000 seeds, not {count}")
    return range(day.toordinal() * 1000, day.toordinal() * 1000 + count)


def night(rungs: tuple[Rung, ...], seeds: range, stop: Callable[[], bool] = lambda: False) -> Night:
    """Every planted market of every rung given, on every seed, by the same `right` the board uses;
    a `stop` ends it part-way and the count says how far it got."""
    jobs = [(r, w, s) for s in seeds for r in rungs for w in (r.asked or PLANTED)]
    wrong: list[Wrong] = []
    tally: dict[str, dict[str, tuple[int, int]]] = {}
    judged = 0
    for r, w, s in jobs:
        if stop():
            break
        ok = right(r, w, s)
        judged += 1
        got, tried = tally.setdefault(r.name, {}).get(w, (0, 0))
        tally[r.name][w] = (got + ok, tried + 1)
        if not ok:
            wrong.append(Wrong(r.name, w, s))
    return Night(len(jobs), judged, tuple(wrong), tally)


def again(rungs: tuple[Rung, ...], wrong: Wrong) -> bool:
    """A wrong answer lived again from its seed alone; True when the rung is right this time."""
    named = {r.name: r for r in rungs}
    if wrong.rung not in named:
        raise ValueError(f"no rung named {wrong.rung} among {sorted(named)}")
    return right(named[wrong.rung], wrong.world, wrong.seed)


def tell(result: Night) -> str:
    """The night as text: markets judged, each wrong answer with its replay command."""
    head = f"night: judged {result.judged} of {result.planned} markets, {len(result.wrong)} wrong"
    lines = [f"WRONG python -m lab.judge again {w.rung} {w.world} {w.seed}" for w in result.wrong]
    verdict = (
        "green" if result.green else "NOT GREEN" + " (nothing to judge)" * (not result.planned)
    )
    return chr(10).join([head, *lines, verdict])


def render(table: Board) -> str:
    """The board as text: a row a rung, each market's right of how many."""
    return chr(10).join(
        f"{rung}: " + ", ".join(f"{w} {right}/{of}" for w, (right, of) in row.items())
        for rung, row in table.items()
    )


CAPITAL, PROBE = 10**8, 10  #: the account in pence, and the tenth of a day's share the probe holds
COSTED = {"costs-3": Plant(4.4), "costs-1.5": Plant(2.2)}  #: edges that are 3 and 1.5 times costs


def paid(world: World) -> judge_costs.Read:
    """The probe: a tenth of an equal share in each line that rose today, held tomorrow, as a book
    at the desk's one schedule of costs and again at twice every one (a tenth, so the account's own
    growth does not bend the straight line through the two)."""
    closes = np.round(world.prices.T * 100).astype(np.int64)
    rose = np.zeros(closes.shape, dtype=np.bool_)
    rose[1:] = closes[1:] > closes[:-1]
    weights = judge_book.take(rose, closes.shape[1]) // PROBE
    return judge_costs.read(closes, weights, CAPITAL, judge_book.Costs())


def spares(world: World, marks: dict[str, float]) -> bool:
    """Passes only a mean daily gain above the floor (nothing) with every cost doubled; the times
    costs could rise is `paid(world).times`, shown beside it."""
    return paid(world).doubled > marks["floor"]


COSTS = Rung("costs", (("floor", 0.0),), spares, COSTED)

LUCKY = {"luck-none": Plant(None, years=10), "luck-edge": Plant(1.0, years=10)}
#: no edge, and a yearly Sharpe of 1.0, ten years each: the second is 3.16 standard errors out
OWNER["luck-none"] = "luck"


TOO_GOOD = 2.0  #: a yearly Sharpe over this, read from the book, is stopped as a likely bug


def too_good(book: judge_book.Book) -> bool:
    """A yearly Sharpe over `TOO_GOOD`, from the same daily book: stopped, never passed."""
    r = book.returns
    spread = float(r.std())
    return spread > 0 and float(r.mean()) / spread * judge_luck.DAYS_A_YEAR**0.5 > TOO_GOOD


def stands(
    book: judge_book.Book,
    trades: int,
    marks: dict[str, float],
    tries: Iterable[judge_tries.Try] = (),
) -> bool:
    """A book passes only with its mean day above cash (none paid) at the mark widened errors, the
    mark rising with every rule ever tried (`tries`, none given: one) and never under the rung's
    own; a figure too good to be true is stopped. One with nothing to judge (under two trades, or
    days that never move) is told apart by the read itself and, a rung's answer being yes or no,
    counts here as no."""
    mark = max(marks["mark"], judge_tries.mark(max(1, judge_tries.count(tries))))
    got = judge_luck.read(book, 0.0, trades, mark)
    return isinstance(got, judge_luck.Read) and got.figure >= mark and not too_good(book)


def sign_book(world: World) -> tuple[judge_book.Book, int]:
    """The yesterday-sign rule held in the market's last line (line 0 drew a tail, 12 of 200 past
    2 where 4 is chance, seen before this choice; the bands also hold on seeds 1000-1199): its book
    the move times yesterday's sign, and its trades, each turn of the sign opening one."""
    r = world.returns[-1]
    sign = np.sign(r[:-1])
    return judge_book.Book((), sign * r[1:]), 1 + int((np.diff(sign) != 0).sum())


def chance(world: World, marks: dict[str, float]) -> bool:
    """The luck rung's answer for a market: its sign book stands at the mark."""
    book, trades = sign_book(world)
    return stands(book, trades, marks)


LUCK = Rung("luck", (("mark", 3.16),), chance, LUCKY)  #: 3.16: the root of ten years

YEARLY = {"dead": Plant(None, fault="dead"), "years-none": Plant(None)}
YEARLY |= {"years-edge": Plant(1.0), "years-four": Plant(1.0, years=4)}
#: an edge of 2.0 turned to a loss of -0.7 five years ago, none, a true 1.0, and four years only
OWNER["years-four"] = "years"
WEAK_SAID = {"years": " [weak: no edge passes about half, never read alone]"}  #: the row says so


def stands_years(book: judge_book.Book, days: tuple[date, ...], marks: dict[str, float]) -> bool:
    """The years rung on a book and the dates it is handed (made-up days or a fund's real sessions):
    its last five whole calendar years together stand above the floor (nothing) in errors and none
    of them is at the worst mark (-2) or below; fewer than five whole years: never a pass."""
    got = judge_years.read(book, days)
    last = [y.span.errors for y in got.years if y.whole][-judge_years.LAST_YEARS :]
    together = got.last_five.errors if got.last_five else None
    ok = all(e is not None and e > marks["worst"] for e in last)
    return together is not None and together > marks["floor"] and ok


def lasting(world: World, marks: dict[str, float]) -> bool:
    """The years rung's answer for a market: its sign book on the market's own days."""
    return stands_years(sign_book(world)[0], dates(world.returns.shape[1])[1:], marks)


YEARS_RUNG = Rung("years", (("floor", 0.0), ("worst", -2.0)), lasting, YEARLY)

MONTH, MONTHS = 21, 12  #: sessions a bar (a month's close: the days' mean and error), bars a year
OWN_YEARS = 10  #: the first ten years are only ever chosen on; the rest are the walk's windows
SET = tuple(range(1, SETTINGS + 1))  #: setting n holds line n-1 whole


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
    return judge_walk.walk(closes, holds, settings, windows, CAPITAL, judge_book.Costs())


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


WALK_MARKS = (("mark", 3.16),)  #: the luck rung's own, over the years not chosen on

WRITTEN: tuple[Rung, ...] = (
    COSTS,
    LUCK,
)  #: the rungs the board asks of strategies, each with its column
DOOR_COLUMNS: dict[str, Column] = {  #: each rung's column, filled before the rung is written
    "costs": (
        COSTS.marks,
        {"costs-3": Answer(True, 0.97, 200), "costs-1.5": Answer(False, 0.97, 200)},
    ),
    "luck": (  #: no edge refused in 99 of 100; an edge passes in 80 of 200 or more
        LUCK.marks,
        {"luck-none": Answer(False, 0.99, 200), "luck-edge": Answer(True, 0.4, 200)},
    ),
    "years": (  #: a weak rung: no edge passes in 75 to 115 of 200, about half (fixed beforehand)
        YEARS_RUNG.marks,
        {
            "dead": Answer(False, 0.8, 50),
            "years-none": Answer(True, 0.375, 200),
            "years-edge": Answer(True, 0.9, 200),
            "years-four": Answer(False, 1.0, 20),
        },
    ),
    "walk": (  #: none refused 99 in 100, a stretch passes 1 in 5 (pilot 5000-5099: 0, 29)
        WALK_MARKS,
        {"none": Answer(False, 0.99, 200), "stretch": Answer(True, 0.2, 200)},
    ),
}


def planted_costs_3(rung: Rung) -> bool:
    """The board's one strategy so far: a planted edge of three times its costs, asked of a rung."""
    return rung.judge(market(0, COSTED["costs-3"]), dict(rung.marks))


def main(argv: list[str]) -> int:
    """`night [YYYY-MM-DD [seeds]]` judges the standing rungs on that day's new seeds; `again <rung>
    <market> <seed>` lives one wrong answer again; no word is the board. Exits 1 on any fault."""
    up = standing(WRITTEN, DOOR_COLUMNS)
    if argv[:1] == ["night"]:
        day = date.fromisoformat(argv[1]) if len(argv) > 1 else date.today()
        result = night(up, seeds_of(day, int(argv[2]) if len(argv) > 2 else 20))
        sys.stdout.write(tell(result) + chr(10))
        return 0 if result.green else 1
    if argv[:1] == ["again"] and len(argv) == 4:
        ok = again(up, Wrong(argv[1], argv[2], int(argv[3])))
        sys.stdout.write(("right" if ok else "wrong") + chr(10))
        return 0 if ok else 1
    sys.stdout.write(render(board(WRITTEN)) + chr(10))
    sys.stdout.write(show("planted-costs-3", WRITTEN, DOOR_COLUMNS, planted_costs_3) + chr(10))
    go(
        WRITTEN,
        DOOR_COLUMNS,
        lambda: sys.stdout.write(f"door open: {len(WRITTEN)} rungs" + chr(10)),
    )
    return 0


if __name__ == "__main__":  #: the board first, so a broken rung shows; exits 1 on any fault
    sys.exit(main(sys.argv[1:]))
