"""ladder_parts - WHAT THE LADDER'S CELLS HOLD IN COMMON (R-RUNNER-237): the part of
`lab/ladder.py` that resolves a cell to its bars and proxy, pools a rule's lines for the folds,
adds the declared rungs to a cell's answers and counts its line. Split out of `lab/ladder.py`,
which imports it and still answers to every name; it never imports the ladder."""

from __future__ import annotations

import hashlib
import math
from array import array
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, overload

from desk import keeper
from desk.command import CAPITAL
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar
from lab import cell, folds, market, reproduce, trials, verdict
from lab.batch import Bars
from lab.cell import Cell
from lab.reproduce import Reproduction
from lab.rung import Answer, Rates, Verdict
from lab.stress import Stressed

RUNGS = "lab"  #: the package whose `rung_*` modules declare the rungs the ladder runs
PROXIES = {"VUAG": "SPY"}  #: a short-history line and the longer series that may stand in for it
#: The market each venue's lines are set beside: the S&P 500 in New York, the FTSE 100 in London.
MARKETS = {"US": "SPY", "LSE": "ISF"}
#: A cell that waits on data is tried again no sooner than this after its last try.
RETRY = timedelta(minutes=30)
FAILED = (ValueError, OSError, keeper.Stale)  #: what may leave a cell unjudged; all else is a bug
REGISTERS = "*.trials.jsonl"  #: every register in the ladder's folder, whichever set began it
UNWIRED = "the ladder does not yet judge by these modules, which declare no RUNG"
NOT_PUBLISHED = "NOT PUBLISHED"  #: a set's table withheld: by its FAULT share or its known answer


@dataclass
class Handed:
    """What a pass's judging leaves the baskets, so publishing judges no line again: by the cell
    as asked, its first rung (None: refused or waiting, as the basket would find it), and by the
    cell as resolved, its stress book."""

    firsts: dict[Cell, Verdict | None] = field(default_factory=dict)
    books: dict[Cell, Stressed] = field(default_factory=dict)

    def spend(self) -> None:
        """Nothing left: a pass begins with none, and publishing uses what it was handed once."""
        self.firsts.clear()
        self.books.clear()


#: What the workers of the last pass left the baskets: the parent's, begun afresh by `ladder.begun`
HANDED = Handed()


@dataclass
class Shared:
    """What the cells of one run hold in common, asked once for each rule."""

    todo: Sequence[Cell]
    registers: Path  #: the folder of every register of trials the desk keeps, its caller's to name
    behind: dict[str, tuple[Reproduction, ...]] = field(default_factory=dict)
    pools: dict[str, verdict.Pool] = field(default_factory=dict)
    handed: Handed = field(default_factory=Handed)


def leave(group: Sequence[Cell], shared: Shared, bars: Bars, pounds: Rates) -> Handed:
    """The group's first rungs (from the rule's pool, made once) and stress books, left for the
    rule's basket: a line the sizing refuses is None, one the pool lacks is not handed (the basket
    judges it), a book the cell's own judging made is kept, one it did not reach is made here."""
    left, pool = shared.handed, shared.pools.get(group[0].strategy) if group else None
    for c in group:
        try:
            made, own, _ = _resolve(c, bars)
            if pool is None or made not in pool.firsts:  #: the pool's door refused its span, not
                continue  #: the cell: the basket judges it as before
            first = pool.firsts[made]
            left.firsts[c] = None if first.refused else first
            if not first.refused:
                reproduced = _made(c.strategy, shared.behind, bars)
                settings = Settings(CAPITAL)
                verdict.stress_answer([(made, own)], settings, pounds, reproduced, left.books)
        except FAILED:  #: the basket meets it as it always did
            left.firsts.pop(c, None)
    return left


class Packed(Sequence[Bar]):
    """A line's bars held as numbers (44 bytes a bar, not a `Bar`'s 628): each price a whole number
    at the line's one count of decimals, the day as its ordinal, the volume beside them. Reading
    gives the same `Bar`s, equal to the last digit."""

    def __init__(self, bars: Sequence[Bar], places: int) -> None:
        self._places = places
        self._days = array("i", (bar.day.toordinal() for bar in bars))
        self._prices = tuple(
            array("q", (int(getattr(bar, name).scaleb(places)) for bar in bars)) for name in _PRICES
        )
        self._volumes = array("q", (bar.volume for bar in bars))

    def __len__(self) -> int:
        return len(self._days)

    @overload
    def __getitem__(self, at: int) -> Bar: ...
    @overload
    def __getitem__(self, at: slice) -> list[Bar]: ...
    def __getitem__(self, at: int | slice) -> Bar | list[Bar]:
        if isinstance(at, slice):
            return [self._bar(i) for i in range(*at.indices(len(self)))]
        return self._bar(at)

    def _bar(self, at: int) -> Bar:
        o, h, low, c = (Decimal(p[at]).scaleb(-self._places) for p in self._prices)
        return Bar(date.fromordinal(self._days[at]), o, h, low, c, self._volumes[at])


_PRICES = ("open", "high", "low", "close")


def pack(bars: Sequence[Bar]) -> Sequence[Bar]:
    """The bars packed, where every price has one count of decimals and fits a 64-bit whole
    number; a line whose prices do not fit that form is kept as it is, never turned to a float."""
    exponents = {getattr(bar, name).as_tuple().exponent for bar in bars for name in _PRICES}
    (exponent,) = exponents if len(exponents) == 1 else (None,)
    if not isinstance(exponent, int) or exponent > 0:
        return bars
    try:
        return Packed(bars, -exponent)
    except OverflowError:
        return bars


def _resolve(c: Cell, bars: Bars) -> tuple[Cell, Sequence[Bar], Line | None]:
    """The cell as judged from its first bar and its market's (no day is judged without its
    market), with its bars (a proxy's where one stands in, beside the proxy's own market). A
    market the keeper refuses has no first bar to start from: the cell's own row and the basket's
    retail rung each read it again and name that gap (#2293)."""
    own = bars(c.line)
    if proxy := _proxy(c.line, own, bars):
        c, own = Cell(c.strategy, proxy, c.start, c.end), bars(proxy)
    try:
        beside = bars(market.line_for(MARKETS[c.line.venue]))
    except keeper.Stale:  #: named where the market is judged, never here (#2293)
        beside = ()
    start = max([c.start, *(bar.day for bar in [*own[:1], *beside[:1]])])
    return Cell(c.strategy, c.line, start, c.end), own, proxy


def _pool(rule: str, shared: Shared, bars: Bars, pounds: Rates) -> verdict.Pool:
    """The rule's lines that can be judged; one that waits is left out of the folds. A proxy is
    pooled once. Only the rule at hand is kept: its bars are most of the memory. Its family
    (easing 1) is every trial of the rule in every register of the folder the run named."""
    if rule not in shared.pools:
        shared.pools.clear()
        firsts, lines, entered = {}, {}, dict[Cell, str]()
        for c in (one for one in shared.todo if one.strategy == rule):
            try:
                made, own, _ = _resolve(c, bars)
                firsts[made] = verdict.ready(made, own, pounds, shared.behind[rule])
            except (ValueError, keeper.Stale):  #: short of history: left out, the others judged
                continue
            except (
                OSError
            ) as error:  #: unread, not short: no cell is judged against a pool one line short
                raise OSError(
                    f"{c.line.symbol}: its first rung could not be read: {error}"
                ) from error
            entered.setdefault(made, trials.name(c))  #: a proxy's second line stays a trial apart
            if not firsts[made].refused:  #: a line the sizing refuses is judged alone, as refused
                lines[made] = pack(own)
        dollars = any(c.line.currency != "GBP" for c in lines)
        data = ";".join(f"{c.line.symbol} {cell.key(c, own).data}" for c, own in lines.items())
        data = hashlib.sha256(data.encode()).hexdigest()
        family = trials.family(sorted(shared.registers.glob(REGISTERS)), rule)
        shared.pools[rule] = verdict.Pool(
            list(lines.items()), firsts, data, dollars, family, entered
        )
    return shared.pools[rule]


def _count(tally: Counter[str], row: verdict.Row, was: verdict.Row | None) -> None:
    """Add one cell's line to the counts."""
    fate = next((k for k in ("error", "refused") if k in row), "kept" if row is was else "judged")
    tally[fate] += 1
    tally[row.get("answer", "none")] += 1
    tally["missed"] += fate in ("kept", "judged") and "unrun" not in row
    tally["short"] += "unrun" in row and "answer" not in row
    tally["every"] += row.get("every", False)
    tally["behind"] += row.get("every", False) and "reproduction" in row


def _made(
    rule: str, behind: dict[str, tuple[Reproduction, ...]], bars: Bars
) -> tuple[Reproduction, ...]:
    """The rule's reproductions of its authors' figures, made once for all its cells, each
    warmed, where its figure names a warm line, and its cash paid, where it names the bills
    line, by that line's bars from the same door; a signal line's likewise."""
    if rule not in behind:
        owed = [figure for figure in reproduce.FIGURES if figure.strategy == rule]
        behind[rule] = tuple(
            reproduce.reproduce(
                f,
                (_traded(f, bars) if f.traded else bars)(f.line),
                bars(f.warm) if f.warm else (),
                bars(f.cash) if f.cash else (),
                bars(f.signal) if f.signal else (),
            )
            for f in owed
        )
    return behind[rule]


def _traded(figure: reproduce.Figure, bars: Bars) -> Bars:
    """The door a figure its author counted on prices as traded is made from: the history's
    own, never another series; a door holding none has not its bars: refused by name, a wait."""
    from lab import history_bars  #: it reads `ladder`, which reads this: the one cycle, met late

    if not isinstance(bars, history_bars.Daily):
        said = f"{figure.strategy}: {figure.line.symbol}: no bars are held as traded"
        raise keeper.Stale(f"{said}; its author counted prices as traded; none here")
    return bars.traded


def _declared(
    judged: dict[str, Any],
    pool: verdict.Pool,
    c: Cell,
    own: Sequence[Bar],
    pounds: Rates,
    made: Sequence[Reproduction],
    found: tuple[Sequence[Any], Sequence[str]],
    months: Rates,
) -> dict[str, Any]:
    """The cell's answers with each rung that its module declares (`rung.found`) added, judged
    on the first rung's verdict and the bills line's `months` (`Rung.cleared`); the row's one
    answer is read again with them present (`_answered`), so a declared soft rung's WEAK counts on
    the scorecard, and `every` is that
    answer's PASS with `verdict.gates`. A rung module that declares none is named unrun. A cell
    with no first rung (the author's result not reproduced) has none to read."""
    declared, waiting = found
    if "trades" not in judged:
        return judged
    modules = ", ".join(name.rpartition(".")[2] for name in waiting)
    if verdict.FIRST_FAILED in judged["unrun"].values():  #: stopped at the first: no rung more
        return judged | {
            "unrun": judged["unrun"] | {one.name: verdict.FIRST_FAILED for one in declared}
        }
    unrun = judged["unrun"] | ({"unwired": f"{UNWIRED}: {modules}"} if waiting else {})
    rungs, added = dict(judged["rungs"]), {}
    for one in declared:
        first = pool.firsts.get(c) or verdict.ready(c, own, pounds, made)
        added[one.name] = one.cleared(first, own, pounds, months)
        rungs[one.name] = [added[one.name][0].name, added[one.name][1]]
    said = _answered(judged.get("answer"), rungs)
    every = judged["every"] and said == Answer.PASS.name and verdict.gates(added)
    answer = {} if said is None else {"answer": said}
    return judged | {"rungs": rungs, "unrun": unrun, "every": every} | answer


def _rated(c: Cell, pounds: Rates, dollars: bool, months: Rates) -> list[str]:
    """The rates in a cell's key, each to its end: the pound's days, where its line or the pool
    holds one in dollars, and the bills line's months from its start, which rung 3 clears."""
    days = sorted(d for d in pounds if d <= c.end and (c.line.currency != "GBP" or dollars))
    held = [f"bills {m} {r}" for m, r in months.items() if c.start.replace(day=1) <= m <= c.end]
    return [f"{d} {pounds[d]}" for d in days] + held


def _answered(was: str | None, rungs: dict[str, list[str]]) -> str | None:
    """The row's one answer by the one rule (`verdict.answered`) over its rungs as written. A row
    unanswered, or short at a HARD gate, keeps the answer judged: no declared rung is HARD, and
    a HARD gate's WEAK (`verdict.reported`) does not say THIN or DOUBT. Past them a WEAK is weak
    to the scorecard, a doubted yearly Sharpe is its stop, and a row short of a HARD or SOFT rung
    stopped at a hard fail (`verdict.one_answer`)."""
    if was is None or any(rungs[n][0] != Answer.PASS.name for n in verdict.HARD if n in rungs):
        return was
    said = {name: Answer.DOUBT if a == "WEAK" else Answer[a] for name, (a, _) in rungs.items()}
    stopped = not set(verdict.HARD + verdict.SOFT) <= set(said)
    yearly = math.inf if said.get("yearly") is Answer.DOUBT else None
    return verdict.answered(said, yearly, stopped)


def _proxy(line: Line, own: Sequence[Bar], bars: Bars) -> Line | None:
    """The line named to stand in for this one, when its bars begin earlier than the line's own."""
    stand = market.line_for(name) if (name := PROXIES.get(line.symbol)) else None
    longer = bars(stand) if stand else ()
    return stand if longer and (not own or longer[0].day < own[0].day) else None


def _due(was: verdict.Row, now: datetime) -> bool:
    """A failed cell is tried again once its last try is 30 minutes old."""
    return "error" in was and now - datetime.fromisoformat(was["tried"]) >= RETRY


UNRATED = "a gap in the pound's rates, to be filled from DEXUSUK: "  #: the cell's words
#: the refusals that say a line's own bars cannot be judged yet: not held, too few, part in dollars
BARS_WAIT = tuple(f"{e.__name__}:" for e in (keeper.Stale, verdict.TooYoung, verdict.UnitStep))


def _unheld(error: str) -> bool:
    """Whether a cell's error is a hole in what it was given (the pound's rates, the line's own
    bars: `BARS_WAIT`), judged again when it is mended, not a fault of the judging."""
    return UNRATED in error or error.startswith(BARS_WAIT)


def faults(rows: Iterable[verdict.Row]) -> tuple[list[str], bool]:
    """One line for each rung that any judged cell FAULTed on: its share of the cells, the rung
    and the commonest reason; and whether the set's table may be published (L20): a cell with any
    rung FAULT, or that ended in an error, is a fault; over `folds.FAULTS_PUBLISHED` of the cells,
    or with no cell judged at all, stops it."""
    kept = list(rows)
    judged = [row["rungs"] for row in kept if "rungs" in row]
    errors = [str(row["error"]) for row in kept if "rungs" not in row and "error" in row]
    broken = Counter(e for e in errors if not _unheld(e))
    waits = Counter(e for e in errors if _unheld(e))  #: not judged, and counted aloud: no FAULT
    cells = len(judged) + sum(broken.values())
    said = [
        f"WAITS: {sum(waits.values())} of {len(kept)} cells wait on their bars: {why}"
        for why, _ in waits.most_common(1)
    ]
    if broken:
        said.append(
            f"FAULT: {sum(broken.values())} of {cells} cells ended in error: "
            f"{broken.most_common(1)[0][0]}"
        )
    for name in dict.fromkeys(n for rungs in judged for n in rungs):
        reasons = Counter(
            r[name][1] for r in judged if name in r and r[name][0] == Answer.FAULT.name
        )
        if reasons:
            why = reasons.most_common(1)[0][0]
            said.append(f"FAULT: {sum(reasons.values())} of {cells} cells at rung {name}: {why}")
    faulted = sum(broken.values()) + sum(
        any(a == Answer.FAULT.name for a, _ in r.values()) for r in judged
    )
    if not (published := bool(judged) and folds.published(faulted, cells)):
        said.append(f"{NOT_PUBLISHED}: {faulted} of {cells} cells FAULT, {len(judged)} judged")
    return said, published
