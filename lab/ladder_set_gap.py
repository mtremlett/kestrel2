"""ladder_set_gap - SET GAP (his 'Yes, card it', 29 Nov, O158), a study and never a rung: on each
of his lines the store holds (`universe.WATCHLIST`, his order), row 101's overnight baseline and
the same-day holding, each trade priced after every cost by the first rung's own pricing and its
gains judged by its own rule (`rung.decide`): whole, in-sample beside out-of-sample (the first
half of the window's sessions and the second: neither row chooses a setting), by the weekday its
buy filled and by the ADX regime at the close it was decided. EVERY SIDE JUDGED IS A TRIAL,
entered in the set's own register before its table is written. Both rows are controls, no
published rule, so no verdict of the ladder is given or promoted: RESEARCH ONLY, never evidence;
no stop guards a night's gap, and a leveraged line decays.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path

from desk.command import CAPITAL  #: every rule's gain is on the desk's one capital
from desk.lines import Line
from desk.orders import Refused, Settings
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import cell, history_bars, ladder, members, rung, trials, universe
from lab.batch import Bars
from lab.block_trend import AdxOver
from lab.cell import Cell
from lab.ladder import FOLDER, Plan
from lab.ladder_set_epon import store
from lab.ladder_survivors import survivors
from lab.ladder_table import NL
from lab.rung import Rates

GAP_SET = Plan("GAP", "set GAP: does a night or a day held earn on his own line?", "GAP")
NIGHT_AND_DAY = ("overnight_baseline", "same_day_baseline")  #: named before any result: its family
ADX = (14, 25)  #: Wilder's own: a trend while his 14-day ADX is over 25, else a range
WEEK = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
#: each split of a cell's trades, every trade on one side of each: so each sums to the whole
SPLITS = (("whole",), ("in-sample", "out-of-sample"), WEEK, ("trend", "range", "no ADX yet"))
RESEARCH = (
    "RESEARCH ONLY: both rows are controls, no published rule, so no verdict of the ladder is "
    "given: never evidence, never promoted. No stop guards a night's gap; a leveraged line decays."
)
GAP_HEAD = ("| rule | line | side | trades | mean after costs | t | answer |", "|" + " --- |" * 7)


def his(home: Path) -> tuple[Line, ...]:
    """His lines the history database holds, in his order."""
    return history_bars.lines(home, universe.WATCHLIST)


def sides(c: Cell, bars: Sequence[Bar], pounds: Rates) -> dict[str, list[Decimal]]:
    """The cell's gains after costs by side: in or out of sample by the day its buy filled, the
    weekday it filled on, and the ADX regime at the close it was decided on."""
    done = rung.priced(cell.run(c, bars), bars, Settings(CAPITAL), pounds)
    read = cell.shown(c, bars)
    inside = [bar.day for bar in read if bar.day >= c.start]
    split: dict[str, list[Decimal]] = {}
    with localcontext(ARITHMETIC):  #: Wilder's averages and each gain, as the cell's and the rung's
        cut, trend = inside[len(inside) // 2], _trending(read)
        for one in done:
            filled = one.held[0]
            for side in (
                "whole",
                SPLITS[1][filled >= cut],
                WEEK[filled.weekday()],
                trend[one.trade.bought],
            ):
                split.setdefault(side, []).append(one.gain)
    return split


def _trending(read: Sequence[Bar]) -> dict[date, str]:
    """Each session's ADX regime from the bars up to its close: a trend, a range, or none yet
    before Wilder's average holds its first n spreads (each from a move, so bar 2n - 1)."""
    adx = AdxOver(*ADX)
    sides = SPLITS[3]
    return {
        bar.day: sides[0] if adx.see(bar, False) else sides[1 + (n < 2 * ADX[0] - 1)]
        for n, bar in enumerate(read)
    }


def _rows(c: Cell, bars: Bars, pounds: Rates) -> list[tuple[str, str]]:
    """The cell's sides that hold a trade, each its trial's name and its line of the table: its
    trades, their mean gain after costs, its t and the first rung's answer; a cell that cannot be
    priced is one line naming why, never every line's table (pattern 20)."""
    named = f"{c.strategy} on {c.line.symbol}.{c.line.venue}"
    try:
        split = sides(c, bars(c.line), pounds)
    except (ValueError, Refused) as why:  #: a line's fault, its bars', or the sizing's refusal
        return [("", f"| {c.strategy} | {c.line.symbol} | FAULT: {why} | 0 | - | - | FAULT |")]
    said = []
    for side in (side for group in SPLITS for side in group if side in split):
        gains = split[side]
        with localcontext(ARITHMETIC):  #: its mean, error and t, as the first rung's own
            found = rung.mean_and_error(gains) if len(set(gains)) > 1 else None
            t = None if found is None else found[0] / found[1]
        mean = "-" if found is None else f"{found[0]:.4%}"
        shown = (mean, "-" if t is None else f"{t:.2f}", rung.decide(len(gains), t).name)
        said.append(
            (
                f"{named} {side}",
                f"| {c.strategy} | {c.line.symbol} | {side} | "
                f"{len(gains)} | {' | '.join(shown)} |",
            )
        )
    return said


def gap(home: Path, bars: Bars, pounds: Rates, lines: Sequence[Line]) -> str:
    """Set GAP on the lines: every side judged entered as a trial, then its table written."""
    todo, notes = survivors(NIGHT_AND_DAY, lines, members.RECORDS)
    order = sorted(todo, key=lambda c: lines.index(c.line))  #: a line's bars read once
    rows = [row for c in order for row in _rows(c, bars, pounds)]
    register = ladder.begun(home, (), GAP_SET)[0].with_suffix(".trials.jsonl")
    count = trials.enter(register, GAP_SET.question, [name for name, _ in rows if name])
    path = home / FOLDER / "sets" / f"{GAP_SET.tag}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    faults = sum(not name for name, _ in rows)  #: a cell no price reached: told, never hidden
    said = f"SET GAP: {len(todo)} cells on {len(lines)} lines, FAULT {faults}, {count} trials, "
    said += f"table {path}"
    top = [f"# {GAP_SET.question}", "", RESEARCH, "", said, ""]
    text = [*top, *GAP_HEAD, *(row for _, row in rows), "", *(f"- {note}" for note in notes), ""]
    path.write_text(NL.join(text), encoding="utf-8")
    return said


def judge(home: Path) -> str:
    """Set GAP on his lines the store holds."""
    make, pounds, _ = store(home)
    return gap(home, make(), pounds, his(home))
