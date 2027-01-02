"""kill_board - THE FALL LINE a paper strategy dies at, written from its own backtest."""

from __future__ import annotations

import json
import statistics
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any, TypeVar

import numpy as np

from lab.judge_book import Costs
from lab.verdict_parts import _keep

LINE_TIMES = 1.5


@dataclass(frozen=True)
class Deaths:
    """The line written: the fall that kills, the backtest's own deepest fall, the day written."""

    fall: float
    backtest_fall: float
    written: date


def deepest_fall(account: Sequence[float]) -> float:
    """The deepest fall from a running high, as a share of that high."""
    high = 0.0
    worst = 0.0
    for value in account:
        high = max(high, value)
        if high > 0:
            worst = max(worst, 1 - value / high)
    return worst


def written(backtest: Sequence[float], on: date) -> Deaths:
    """The fall line from a backtest's closes; a backtest that never fell is refused."""
    worst = deepest_fall(backtest)
    if worst <= 0:
        raise ValueError("backtest never fell: a line of nothing would stop every strategy")
    return Deaths(LINE_TIMES * worst, worst, on)


def broken(deaths: Deaths, paper: Sequence[float]) -> str:
    """Empty while the paper record's fall is within the line, else the words naming it broken."""
    fall = deepest_fall(paper)
    if fall <= deaths.fall:
        return ""
    return (
        f"broken: paper fell {fall:.1%}, past the line {deaths.fall:.1%} written "
        f"{deaths.written} (backtest's deepest {deaths.backtest_fall:.1%})"
    )


TURNOVER_TIMES = 2.0


@dataclass(frozen=True)
class TurnoverLine:
    """The turnover line written: a year's trading that kills, the backtest's own, the day."""

    turnover: float
    backtest_turnover: float
    written: date


def turnover_written(backtest_turnover: float, on: date) -> TurnoverLine:
    """The turnover line from a backtest's yearly share of account traded; zero is refused."""
    if backtest_turnover <= 0:
        raise ValueError("backtest never traded: a line of nothing would stop every strategy")
    return TurnoverLine(TURNOVER_TIMES * backtest_turnover, backtest_turnover, on)


def turnover_broken(line: TurnoverLine, paper_turnover: float) -> str:
    """Empty while paper trades within the line a year, else the words naming it broken."""
    if paper_turnover <= line.turnover:
        return ""
    return (
        f"broken: paper traded {paper_turnover:.1f} times its account a year, past the line "
        f"{line.turnover:.1f} written {line.written} (backtest's {line.backtest_turnover:.1f})"
    )


COST_TIMES = 1.25
ONE_SHARE = "one share"  # the size a cost line is worked out at; a line without it is old


@dataclass(frozen=True)
class CostLine:
    """The cost line written: a trade's cost that kills, the backtest's own average, the day."""

    cost: float
    backtest_cost: float
    written: date
    size: str = ONE_SHARE


def one_share_costs(prices: Sequence[float], costs: Costs) -> list[float]:
    """Each trade's cost share done as one share at its price, the size a paper trial trades."""
    return [costs.of(round(price)) / price for price in prices]


def cost_written(backtest: Sequence[float], on: date) -> CostLine:
    """The cost line from each backtest trade's cost share; a backtest paying nothing is refused."""
    average = sum(backtest) / len(backtest) if backtest else 0.0
    if average <= 0:
        raise ValueError("backtest paid no cost: a line of nothing would stop every strategy")
    return CostLine(COST_TIMES * average, average, on)


def cost_broken(line: CostLine, paper: Sequence[float]) -> str:
    """Empty with no trade or an average within the line, else the words naming it broken."""
    if not paper:
        return ""
    average = sum(paper) / len(paper)
    if average <= line.cost:
        return ""
    return (
        f"broken: paper paid {average:.2%} a trade, past the line {line.cost:.2%} written "
        f"{line.written} (backtest's {line.backtest_cost:.2%})"
    )


MIN_INDEX_DAYS = 5


@dataclass(frozen=True)
class IndexLine:
    """The index line written: the correlation that kills, the backtest's own, the day."""

    correlation: float
    backtest_correlation: float
    written: date


def _correlation(own: Sequence[float], index: Sequence[float]) -> float | None:
    """Correlation of paired daily moves; None when too short or either side is flat.

    Raises ValueError when the two series differ in length: misaligned days are a data fault.
    """
    if len(own) != len(index):
        raise ValueError(f"series of different length: {len(own)} days against {len(index)}")
    if len(own) < 2:
        return None
    if len(set(own)) < 2 or len(set(index)) < 2:
        return None
    return statistics.correlation(own, index)


def index_written(backtest: Sequence[float], index: Sequence[float], on: date) -> IndexLine:
    """The index line, halfway from the backtest's correlation up to one; a flat one is refused."""
    found = _correlation(backtest, index)
    if found is None:
        raise ValueError("backtest too flat to give a correlation with the index")
    return IndexLine(found + (1 - found) / 2, found, on)


def index_broken(line: IndexLine, paper: Sequence[float], index: Sequence[float]) -> str:
    """Empty with too few days or a correlation within the line, else the words naming it."""
    found = _correlation(paper, index)
    if found is None or len(paper) < MIN_INDEX_DAYS or found <= line.correlation:
        return ""
    return (
        f"broken: paper moved {found:.2f} with the index, past the line {line.correlation:.2f} "
        f"written {line.written} (backtest's {line.backtest_correlation:.2f})"
    )


@dataclass(frozen=True)
class DeathFile:
    """A strategy's four death lines as one file, named for it and dated the day written."""

    strategy: str
    written: date
    fall: Deaths
    cost: CostLine
    turnover: TurnoverLine
    index: IndexLine


@dataclass(frozen=True)
class Record:
    """A strategy's series: closes, each trade's cost, yearly turnover, daily moves, index moves."""

    closes: Sequence[float]
    costs: Sequence[float]
    yearly_turnover: float
    moves: Sequence[float]
    index_moves: Sequence[float]
    ticket_closes: Sequence[float] = ()  #: a backtest's account of one share a line held


def one_share_closes(prices: np.ndarray[Any, Any], held: np.ndarray[Any, Any]) -> list[float]:
    """The account of one share of each line held over each night and nothing else, before costs:
    days by lines; a day after holding none is flat."""
    mine = held[:-1] > 0
    before = np.where(mine, prices[:-1], 0.0).sum(axis=1)
    worth = np.where(mine, prices[1:], 0.0).sum(axis=1)
    gains = np.divide(worth, before, out=np.ones(len(before)), where=before > 0)
    return [1.0, *np.cumprod(gains).tolist()]


def death_file(strategy: str, backtest: Record, on: date) -> DeathFile:
    """Write the four lines from a strategy's own backtest, all dated the one day."""
    return DeathFile(
        strategy,
        on,
        written(backtest.closes, on),
        cost_written(backtest.costs, on),
        turnover_written(backtest.yearly_turnover, on),
        index_written(backtest.moves, backtest.index_moves, on),
    )


def lines_broken(file: DeathFile, paper: Record) -> tuple[str, ...]:
    """One line of words per broken line, each opening with its name and the strategy's."""
    named = (
        ("fall", broken(file.fall, paper.closes)),
        ("cost", cost_broken(file.cost, paper.costs)),
        ("turnover", turnover_broken(file.turnover, paper.yearly_turnover)),
        ("index", index_broken(file.index, paper.moves, paper.index_moves)),
    )
    return tuple(f"{name} line, {file.strategy}: {words}" for name, words in named if words)


def ticket_refused(file: DeathFile | None, strategy: str, day: date) -> str:
    """Empty when the strategy's own file was written before the day, else why it is refused."""
    if file is None:
        return f"no death file for {strategy}: no ticket"
    if file.strategy != strategy:
        return f"death file is {file.strategy}'s, not {strategy}'s: no ticket"
    if file.written >= day:
        return f"death file for {strategy} written {file.written}, not before {day}: no ticket"
    return ""


RANGE_SESSIONS = 60
RANGE_TAIL = 0.05  #: one stretch in twenty falls under the range, and one in twenty rises over it


@dataclass(frozen=True)
class Range:
    """What a strategy's own history predicts of so many sessions: the gain or loss one stretch in
    twenty falls under, the one as many rise above, the day written. Told; it stops nothing."""

    low: float
    high: float
    sessions: int
    written: date


def range_written(backtest: Sequence[float], on: date) -> Range:
    """The range over every stretch of sixty sessions of a backtest's closes. ValueError on fewer
    than twenty stretches, where one in twenty is none, or an account no gain can be read from."""
    fewest = RANGE_SESSIONS + round(1 / RANGE_TAIL)
    if len(backtest) < fewest:
        raise ValueError(f"history too short: {len(backtest)} closes, {fewest} needed")
    worth = np.array(backtest, dtype=float)
    if not (np.isfinite(worth) & (worth > 0)).all():
        raise ValueError("backtest has a close that is no positive number")
    gains = worth[RANGE_SESSIONS:] / worth[:-RANGE_SESSIONS] - 1
    low, high = np.quantile(gains, (RANGE_TAIL, 1 - RANGE_TAIL))
    return Range(float(low), float(high), RANGE_SESSIONS, on)


_Line = TypeVar("_Line", Deaths, CostLine, TurnoverLine, IndexLine, Range)
DEATH_LINES_FILE = "death_lines.json"


@dataclass(frozen=True)
class Board:
    """A strategy's four death lines, each carrying the day it was written, its tickets' fall line,
    None until made, its predicted range, None where none was made with the lines, and its
    tickets' range at one share a line, None until made."""

    fall: Deaths
    cost: CostLine
    turnover: TurnoverLine
    index: IndexLine
    ticket: Deaths | None = None
    range: Range | None = None
    ticket_range: Range | None = None


def _stored(board: Board) -> dict[str, dict[str, object]]:
    """The board as plain data, each day as text."""
    out: dict[str, dict[str, object]] = {}
    for name, line in asdict(board).items():
        if line is None:
            continue
        out[name] = {**line, "written": line["written"].isoformat()}
    return out


def _read(path: Path) -> dict[str, dict[str, dict[str, object]]]:
    """The file's strategies, empty when none was ever kept."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        found: dict[str, dict[str, dict[str, object]]] = json.load(handle)
    return found


def _line(kind: type[_Line], data: dict[str, Any]) -> _Line:
    """One line rebuilt from its stored data."""
    day = date.fromisoformat(str(data["written"]))
    return kind(**{**data, "written": day})


def kept(folder: Path, strategy: str) -> Board | None:
    """The strategy's kept lines, or None when it has none or its cost line names no size. Read only
    by `keep` and the handoff, both of which treat None as no ticket yet; `keep` then patches the
    old cost line alone, so the other three lines are never lost."""
    data = _read(folder / DEATH_LINES_FILE).get(strategy)
    if data is None or "size" not in data["cost"]:
        return None
    return Board(
        _line(Deaths, data["fall"]),
        _line(CostLine, data["cost"]),
        _line(TurnoverLine, data["turnover"]),
        _line(IndexLine, data["index"]),
        _line(Deaths, data["ticket"]) if "ticket" in data else None,
        _line(Range, data["range"]) if "range" in data else None,
        _line(Range, data["ticket_range"]) if "ticket_range" in data else None,
    )


def keep_ticket(folder: Path, strategy: str, line: Deaths | None, span: Range | None) -> None:
    """Keep the tickets' fall line and range beside the strategy's four, each once: one kept is
    never replaced, and one not made is not written."""
    path = folder / DEATH_LINES_FILE
    everything = _read(path)
    mine = everything[strategy]
    new = {
        name: {**asdict(made), "written": made.written.isoformat()}
        for name, made in (("ticket", line), ("ticket_range", span))
        if made is not None and name not in mine
    }
    if new:
        mine.update(new)
        _keep(path, json.dumps(everything, indent=1, sort_keys=True))


def unsized(folder: Path) -> list[str]:
    """The strategies whose kept cost line names no size, so that `kept` reads them as unkept."""
    return [n for n, d in _read(folder / DEATH_LINES_FILE).items() if "size" not in d["cost"]]


def keep(folder: Path, strategy: str, board: Board) -> str | None:
    """Keep the lines once, the file swapped in whole; the same again changes nothing, a different
    set is refused. A cost line kept with no size is replaced alone, the words naming both; one
    whose two figures are the new line's own was at one share all along: it is only marked so, and
    the day it was truly written stands."""
    existing = kept(folder, strategy)
    if existing is not None:
        if existing != board:
            raise ValueError(f"{strategy}: lines already kept differ; a fresh judgement is needed")
        return None
    path = folder / DEATH_LINES_FILE
    everything = _read(path)
    old = everything.get(strategy)
    if old is None:
        everything[strategy] = _stored(board)
        said = None
    else:
        old_cost, new = float(str(old["cost"]["cost"])), _stored(board)["cost"]
        same = all(old["cost"][part] == new[part] for part in ("cost", "backtest_cost"))
        said = (
            f"{strategy}: cost line kept at {old_cost:.2%} was at one share already: marked so, "
            f"written {old['cost']['written']}"
            if same
            else f"{strategy}: cost line kept at {old_cost:.2%} before one share is replaced by "
            f"{board.cost.cost:.2%}; the other three lines stay as kept"
        )
        old["cost"] = new | ({"written": old["cost"]["written"]} if same else {})
    _keep(path, json.dumps(everything, indent=1, sort_keys=True))
    return said


BACKTEST_DAYS = 2520
NEXT_YEAR_DAYS = 252
DAILY_VOL = 0.01
CLAIMED_SHARPE = 1.0  # every backtest shows this edge; the planted Sharpe is the next year's
_YEAR_ROOT = 252**0.5
BACKTEST_PULL = 0.2  # each planted backtest's correlation with its index: its own bet


def _closes(gains: Sequence[float]) -> list[float]:
    """An account's closes, starting from one, after each daily gain."""
    account = 1.0
    closes: list[float] = []
    for gain in gains:
        account *= 1 + gain
        closes.append(account)
    return closes


def false_stops(seed: int, strategies: int, sharpe: float) -> float:
    """Share of planted strategies of a true Sharpe whose next year falls past their own line.

    The index line tells its own beside this one: index_stops.
    """
    if strategies < 1:
        raise ValueError(f"strategies must be at least one, got {strategies}")
    rng = np.random.default_rng(seed)
    mean = sharpe * DAILY_VOL / _YEAR_ROOT
    claimed = CLAIMED_SHARPE * DAILY_VOL / _YEAR_ROOT
    stopped = 0
    for _ in range(strategies):
        backtest = rng.normal(claimed, DAILY_VOL, BACKTEST_DAYS).tolist()
        year = rng.normal(mean, DAILY_VOL, NEXT_YEAR_DAYS).tolist()
        line = written(_closes(backtest), date(2026, 12, 26))
        if deepest_fall(_closes(year)) > line.fall:
            stopped += 1
    return stopped / strategies


def _pulled(rng: np.random.Generator, index: np.ndarray[Any, Any], pull: float) -> list[float]:
    """Daily gains whose correlation with the index is the pull, at the planted daily vol."""
    own = rng.normal(0.0, 1.0, len(index))
    gains = DAILY_VOL * (pull * index + (1 - pull**2) ** 0.5 * own)
    return [float(g) for g in gains]


def index_stops(seed: int, strategies: int, correlation: float) -> float:
    """Share of planted strategies, backtest at BACKTEST_PULL, stopped by a year at correlation."""
    if strategies < 1:
        raise ValueError(f"strategies must be at least one, got {strategies}")
    rng = np.random.default_rng(seed)
    stopped = 0
    for _ in range(strategies):
        index = rng.normal(0.0, 1.0, BACKTEST_DAYS)
        backtest = _pulled(rng, index, BACKTEST_PULL)
        line = index_written(backtest, (DAILY_VOL * index).tolist(), date(2026, 12, 26))
        year = rng.normal(0.0, 1.0, NEXT_YEAR_DAYS)
        paper = _pulled(rng, year, correlation)
        if index_broken(line, paper, (DAILY_VOL * year).tolist()):
            stopped += 1
    return stopped / strategies
