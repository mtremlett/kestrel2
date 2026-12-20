"""judge - THE NEW LADDER'S DOOR, `python -m lab.judge`: a table, a row a planted market, a column
a rung, says what each rung must answer; a column is filled, its marks frozen, before its rung is
written. No real prices start while an answer is empty or wrong."""

from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import date
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_final, judge_inputs, judge_parity, judge_rung
from lab.judge_rung import BOOK_PENCE as CAPITAL  #: the account in pence, read by the board
from lab.judge_rung import Answer as Answer
from lab.judge_rung import Column as Column
from lab.judge_rung import Rung as Rung
from lab.worlds import (
    BROKEN,
    FALSE,
    HISTORY,
    MENDED,
    YEAR,
    Plant,
    World,
    make,
)

__all__ = ["CAPITAL"]  #: `BOOK_PENCE` under the name the board reads
PLANTED = {f"edge-{e}": Plant(e) for e in (1.0, 0.7, 0.4)}  #: and none, and only the ride
PLANTED |= {"none": Plant(None), "ride": Plant(None, ride=True)}
PLANTED |= {
    f: Plant(None, fault=f) for f in BROKEN + HISTORY + MENDED + FALSE
}  #: and one fault a market, each its own row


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
            rung.judge(lived(plant, s), dict(rung.marks)) == a.passes for s in range(a.markets)
        )
        if ok / a.markets < a.rate:
            out.append(f"{rung.name}: {world} must {'pass' if a.passes else 'refuse'} {a.rate}")
    return out


Finals = dict[str, tuple[judge_final.Final, ...]]  #: a kind of planted strategy -> its answers
SHORT_KINDS = {"none": (0.0, False), "rides": (0.0, True), "edge": (1.0, False)}  #: sharpe, a ride


Ask = Callable[[str, int], judge_final.Final]  #: a kind of planted strategy, a seed -> its answer


class Run(NamedTuple):
    """The whole ladder's answers for every kind of planted strategy, and each fault said aloud."""

    finals: Finals
    faults: tuple[str, ...]


def short_answer(kind: str, seed: int) -> judge_final.Final:
    """The whole ladder's final answer for one kind's planted strategy on one seed's short market,
    a crash named in it."""
    sharpe, ride = SHORT_KINDS[kind]
    years = judge_final.SHORT_YEARS
    strategy, named = judge_final.crashed(seed, sharpe, years)
    strategy = judge_final.riding(seed, years) if ride else strategy
    return judge_final.answer(strategy, named, seed)


def whole(
    seeds: range = judge_final.SHORT_SEEDS, ask: Ask = short_answer, kinds: tuple[str, ...] = ()
) -> Run:
    """Every kind (`SHORT_KINDS` when none given) asked on every seed. A kind whose answer fails is
    named with why, and the others are answered still (PF65); a run that judged nothing (PF63), or
    whose every kind gave one same figure (PF66), is a fault said aloud, never ok."""
    finals: dict[str, tuple[judge_final.Final, ...]] = {}
    faults = []
    for kind in kinds or tuple(SHORT_KINDS):
        try:
            finals[kind] = tuple(ask(kind, seed) for seed in seeds)
        except (ValueError, ArithmeticError) as why:  #: named, and the next kind is asked
            faults.append(f"{kind} not answered: {type(why).__name__}: {why}")
    rows = {kind: counts(got) for kind, got in finals.items() if got}
    if not rows:
        faults.append("the run judged nothing")
    elif len(finals) > 1 and len(set(rows.values())) == 1:
        faults.append(f"one figure in every row: {next(iter(rows.values()))} for {sorted(rows)}")
    return Run(finals, tuple(faults))


def counts(got: tuple[judge_final.Final, ...]) -> tuple[int, int, int]:
    """Passed, the paper trial or better, and how many were asked: every figure told is these."""
    passed = sum(f.verdict is judge_final.Verdict.PASSED for f in got)
    return passed, sum(f.verdict is not judge_final.Verdict.REFUSED for f in got), len(got)


def told(run: Run) -> list[str]:
    """Each kind's figures, counted from its answers (PF69), and beside its refusals the chance a
    true 0.7 had of passing, so no refusal reads as no edge (PF67); then each fault."""
    from lab import judge_rates  #: it reads this door, so it is read when told, never at import

    (passed, better), of = judge_rates.MEASURED["edge-0.7"], judge_rates.PER_KIND
    power = f"a true 0.7 passes {passed} of {of} and reaches the trial {better} of {of}"
    power += " on 25-year markets"
    lines = []
    for kind, got in run.finals.items():
        p, b, n = counts(got)
        lines.append(f"{kind}: passed {p}, trial or better {b}, refused {n - b} of {n}")
        lines[-1] += f" ({power})" * (n > b)
    return lines + [f"FAULT {f}" for f in run.faults]


def missed(
    finals: Finals, rates: Mapping[str, tuple[int, int]] = judge_final.SHORT_RATES
) -> list[str]:
    """Each kind whose final answers miss its frozen rate (a true edge: passing at least its
    floor; the rest: passing and reaching the trial at most theirs), naming the rung that refused
    most (`most_refusing`); a kind with no answer is a fault."""
    out = [f"no frozen rate for {kind}" for kind in SHORT_KINDS if kind not in rates]
    for kind, (most, trial) in rates.items():
        got = finals.get(kind, ())
        passed, better, _ = counts(got)
        edge = SHORT_KINDS.get(kind, (0.0, False))[0] > 0  #: no strategy: no answer
        if not got or (passed < most if edge else passed > most or better > trial):
            out.append(
                f"no final answer for {kind}"
                if not got
                else f"{kind} final answers miss {(most, trial)}: passed {passed}, trial or "
                f"better {better} of {len(got)}, refused most by {most_refusing(got)}"
            )
    return out


def most_refusing(got: tuple[judge_final.Final, ...]) -> str:
    """The rung that refused most: most often alone, then most often at all."""
    alone = Counter(f.refused[0] for f in got if len(f.refused) == 1)
    named = Counter(n for f in got for n in f.refused)
    return max(named, key=lambda n: (alone[n], named[n]), default="no rung")


def go(
    rungs: tuple[Rung, ...],
    table: dict[str, Column],
    real: Callable[[], object],
    run: Callable[[], Run] = whole,
) -> object:
    """Start a set of real prices only with every planted answer right and the planted strategies'
    final answers holding their frozen rates, the run faultless; else name each fault."""
    found = [f for r in rungs for f in faults(r, table.get(r.name))] + ["no rung"] * (not rungs)
    got = run()
    found += [*got.faults, *missed(got.finals)]
    if found:
        raise ValueError("door shut: " + "; ".join(found))  #: each fault names rung and market
    return real()


DESK_COSTS = judge_parity.DeskCosts()  #: the ladder's account priced by the desk's own schedule


def sent_on(
    final: judge_final.Final,
    closes: NDArray[np.int64],
    weights: NDArray[np.int64],
    send: Callable[[], object],
    open_: NDArray[np.bool_] | None = None,
    splits: NDArray[np.int64] | None = None,
    costs: judge_book.Costs = DESK_COSTS,
    desk_charged: bool = True,
) -> object | None:
    """A strategy passed or sent to the paper trial goes on only when its daily account, lived once
    in the desk's own engine on the same prices (`judge_parity`), agrees to the penny every day;
    else the first day that differs is named with both accounts' pence. A refused one goes
    nowhere."""
    if final.verdict is judge_final.Verdict.REFUSED:
        return None
    seen = judge_parity.compare(closes, weights, CAPITAL, costs, open_, splits, desk_charged)
    if seen.first is not None:
        one = seen.first
        raise ValueError(
            f"not sent on: day {one.day}: the ladder's {one.ladder}p, the desk's {one.desk}p, "
            f"{seen.differing} of {seen.days} days differ"
        )
    return send()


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
    named = np.array([f"s{t:05d}" for t in range(held.shape[1])], dtype=object)  # named once
    sessions = named[held.any(axis=0)].tolist()
    lines = {
        f"line-{i}": (
            judge_inputs.Basis.ADJUSTED if i in world.adjusted else judge_inputs.Basis.TRADED,
            named[row].tolist(),
        )
        for i, row in enumerate(held)
    }
    return judge_inputs.read_lines(lines, sessions, FIRST_JUDGED, judge_inputs.Basis.TRADED)


def market(seed: int, plant: Plant) -> World:
    """A planted market as the command hands it to a rung: each line the units or the histories
    reader refuses is left out, and the other lines go on; a split on record is mended in the days
    before it."""
    return mend(make(seed, plant))


def lived(plant: Plant | Callable[[int], World], seed: int) -> World:
    """A market a rung is asked: a plant made as the command hands it, or the rung's own maker."""
    return market(seed, plant) if isinstance(plant, Plant) else plant(seed)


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


OWNER = {"none": "chance", "pence": "command", "died": "alive"}
OWNER |= dict(young="command", missing="command", adjusted="command")
OWNER |= dict(short="span", late="span", holed="span")
PLACED = judge_rung.discover()  #: every rung file, in its place: a new rung is a new file
SIDED = judge_rung.sides()  #: rungs read apart from the board, each its own file's gift
OWNER |= judge_rung.owners(PLACED) | {w: n for s in SIDED for w, n in s.owns.items()}
#: the one rung that must refuse each planted market (a pence line: the command, before any rung)
Board = dict[str, dict[str, tuple[int, int]]]  #: rung -> market -> (seeds right, seeds tried)


def right(rung: Rung, world: str, seed: int) -> bool:
    """One rung, one planted market, one seed: right when it refuses what it owns, else passes."""
    plant = (rung.asked or PLANTED)[world]
    return rung.judge(lived(plant, seed), dict(rung.marks)) == must_pass(rung.name, world)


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


WRITTEN: tuple[Rung, ...] = tuple(p.rung for p in PLACED)  #: the rungs the board asks of strategies
DOOR_COLUMNS: dict[str, Column] = judge_rung.columns(PLACED) | {s.name: s.column for s in SIDED}
WEAK_SAID = {p.rung.name: p.weak for p in PLACED if p.weak}  #: the row says so
PROBES = judge_rung.probes()  #: the markets the board shows a strategy on


def probed(plant: Plant) -> Callable[[Rung], bool]:
    """The board's strategy: a planted market, asked of a rung."""
    return lambda rung: rung.judge(market(0, plant), dict(rung.marks))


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
    for name, plant in PROBES.items():
        sys.stdout.write(show(name, WRITTEN, DOOR_COLUMNS, probed(plant)) + chr(10))
    got = whole()
    sys.stdout.write(chr(10).join(told(got)) + chr(10))
    go(
        WRITTEN,
        DOOR_COLUMNS,
        lambda: sys.stdout.write(f"door open: {len(WRITTEN)} rungs" + chr(10)),
        lambda: got,
    )
    return 0


if __name__ == "__main__":  #: the board first, so a broken rung shows; exits 1 on any fault
    sys.exit(main(sys.argv[1:]))
