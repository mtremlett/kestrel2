"""judge_results - EVERY STRATEGY'S ANSWER, RUNG BY RUNG, KEPT AND READ BACK AS ONE TABLE.

`python -m lab.judge_results` prints a line a strategy: its verdict, each rung it failed on with
its figure against that rung's mark, then each it passed; `python -m lab.judge_results "<name>"`
one strategy alone. The board keeps a row here as it answers each strategy; an answer kept before
this file reads its yes and no from the final judge's own rows, its figures said as not kept.
A figure is what the rung itself compares, read again and told: it judges nothing."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np

from lab import (
    judge,
    judge_board_crash,
    judge_book,
    judge_costs,
    judge_final,
    judge_market,
    judge_rung_chance,
    judge_rung_command,
    judge_rung_crash,
    judge_rung_market,
    judge_rung_recent,
    judge_rung_stress,
    judge_years,
)
from lab.judge_holdings import Holdings
from lab.judge_rung import BOOK_PENCE, Rung
from lab.worlds import World

RESULTS = Path("judge", "rungs.jsonl")  #: each answer with its figures, under KESTREL2_DATA
Marks = Mapping[str, float]
Figure = tuple[float | None, float]  #: what the rung read (None: nothing to read), and its mark


def _prices(h: Holdings) -> np.ndarray[Any, np.dtype[np.float64]]:
    """The closes a line a row, one of nothing a hole."""
    return np.where(h.closes > 0, h.closes, np.nan).T.astype(np.float64)


def _span(h: Holdings, marks: Marks) -> Figure:
    return float(np.isnan(_prices(h)).all(axis=0).sum()), marks["lacked"]


def _costs(h: Holdings, marks: Marks) -> Figure:
    read = judge_costs.read(h.closes, h.held(), BOOK_PENCE, judge_book.Costs())
    return float(read.doubled), marks["floor"]


def _years(h: Holdings, marks: Marks) -> Figure:
    """The last five years together, or the worst of them when that is what refuses."""
    got = judge_years.read(h.own_book()[0], h.days)
    last = [y.span.errors for y in got.years if y.whole][-judge_years.LAST_YEARS :]
    worst = min((e for e in last if e is not None), default=None)
    if worst is not None and worst <= marks["worst"]:
        return float(worst), marks["worst"]
    together = got.last_five.errors if got.last_five and None not in last else None
    return None if together is None else float(together), marks["floor"]


def _stress(h: Holdings, marks: Marks) -> Figure:
    prices, held = h.closes.T.astype(np.float64), h.held().T > 0
    n = judge_rung_stress.SESSIONS
    through = np.lib.stride_tricks.sliding_window_view(held[:, :-1], n, axis=1).all(axis=2)
    after = prices[:, n:] / prices[:, :-n]
    return float(1 - np.fmin.reduce(after[through], initial=1.0)), marks["most"]


def _alive(h: Holdings, marks: Marks) -> Figure:
    tail = _prices(h)[:, -int(marks["sessions"]) - 1 :]
    return float((~(np.nanmax(tail, axis=1) > np.nanmin(tail, axis=1))).sum()), 0.0


def _command(h: Holdings, marks: Marks) -> Figure:
    prices = _prices(h)
    blank = np.zeros_like(prices)
    world = World(returns=blank, swing=blank[0], falls=(), prices=prices)
    return float(len(judge_rung_command.left_out(world))), marks["refused"]


def _chance(h: Holdings, marks: Marks) -> Figure:
    held = h.held()
    first = int(np.argmax(held.any(axis=1)))
    moves = np.nan_to_num(np.diff(np.log(_prices(h).T), axis=0))[first:]
    on = (held[first:-1] > 0).astype(np.float64)
    rng = np.random.default_rng(judge_rung_chance.DRAW_SEED)
    got = float((on * moves).mean())
    drawn = np.array(
        [
            float((on * moves[rng.permutation(len(moves))]).mean())
            for _ in range(judge_rung_chance.ORDERINGS)
        ]
    )
    return float(np.mean((drawn < got) | np.isclose(drawn, got, rtol=1e-9, atol=0.0))), marks[
        "beaten"
    ]


def _market(h: Holdings, marks: Marks) -> Figure:
    """The lower of what is left after the market's share and beside every fund held equally at the
    same risk."""
    got = judge_rung_market.beside(h.own_book()[0], h.closes)
    if not isinstance(got, judge_market.Read):
        return None, marks["left"]
    return float(min(got.after_market_errors, got.after_lines_errors)), marks["left"]


def _recent(h: Holdings, marks: Marks) -> Figure:
    """How far past the nearest plain yardstick; or, when that is what refuses, how far from the
    years before, or how many of the last five years were up."""
    got = judge_rung_recent.own(h)
    if got is None:
        return None, marks["up"]
    if got.up < marks["up"]:
        return float(got.up), marks["up"]
    if got.changed is None or got.changed <= marks["same"]:
        return got.changed, marks["same"]
    return got.plain, marks["plain"]


def _crash(h: Holdings, marks: Marks) -> Figure:
    """The worst named crash's cost; none when one could not be tested and no other refused."""
    book = judge_book.run(h.closes, h.held(), judge.CAPITAL, judge_book.Costs())
    named = judge_board_crash.named(h.days)
    fell = [judge_rung_crash._from_peak(book, judge.CAPITAL, c) for c in named if c.first]
    worst = max(fell, default=0.0)
    if len(fell) < len(named) and worst <= marks["limit"]:
        return None, marks["limit"]
    return float(worst), marks["limit"]


#: each rung's figure, and its words: what it is, and how it must stand to its mark. Luck's, the
#: walk's and survival's are the final judge's own, handed over with the answer.
RUNG_FIGURES: dict[str, Callable[[Holdings, Marks], Figure]] = {
    "span": _span,
    "costs": _costs,
    "years": _years,
    "stress": _stress,
    "alive": _alive,
    "command": _command,
    "chance": _chance,
    "market": _market,
    "recent": _recent,
    "crash": _crash,
}
RUNG_WORDS = {
    "span": "sessions no fund has, at most",
    "costs": "pence a day at double costs, over",
    "luck": "errors above nothing, at least",
    "years": "errors in the last five years, over",
    "survival": "errors, at least",
    "stress": "worst five-day fall held, at most",
    "alive": "funds that stopped moving, at most",
    "walk": "errors after the fifth year, told alone where nothing was chosen, beside",
    "command": "funds refused, at most",
    "chance": "share of shuffled histories beaten, over",
    "market": "errors left beyond the market, at least",
    "recent": "errors past the plain yardsticks, or what refused of the last five years, at least",
    "crash": "worst fall in a named crash, at most",
}


def figures(
    h: Holdings, up: Iterable[Rung], said: Mapping[str, judge_final.Said]
) -> dict[str, list[object]]:
    """Each rung's yes or no, its figure and its mark; a rung with no figure of its own named here
    keeps none, said so in the table."""
    out: dict[str, list[object]] = {}
    for rung in up:
        one = said[rung.name]
        figure, mark = one.figure, one.mark
        if rung.name in RUNG_FIGURES:
            figure, mark = RUNG_FIGURES[rung.name](h, dict(rung.marks))
        told = None if figure is None or not np.isfinite(figure) else round(float(figure), 6)
        out[rung.name] = [one.passed, told, mark]
    return out


def keep(
    data: Path, strategy: str, verdict: str, rungs: dict[str, list[object]], judged: date, code: str
) -> bool:
    """THE ONE WRITER of `RESULTS`: one line a strategy's answer under the ladder's `code` mark,
    written only when it says something new; True when written."""
    path = data / RESULTS
    row = {"strategy": strategy, "verdict": verdict, "rungs": rungs, "ladder": code}
    mine = [old for old in judge_final._rows(path) if old["strategy"] == strategy]
    if mine and {k: mine[-1].get(k) for k in row} == row:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row | {"judged": judged.isoformat()}) + "\n")
    return True


def newest(data: Path) -> dict[str, dict[str, Any]]:
    """Each strategy's newest answer, by name: from `RESULTS`, else from the final judge's rows,
    whose rungs kept a yes or no and luck alone a figure."""
    out: dict[str, dict[str, Any]] = {}
    for old in judge_final._rows(data / judge_final.VERDICTS):
        row: dict[str, Any] = dict(old)
        rungs = {name: [said == "pass", None, None] for name, said in row["rungs"].items()}
        if row.get("luck") and judge_final.LUCK in rungs:
            rungs[judge_final.LUCK][1:] = row["luck"]
        out[row["strategy"]] = row | {"rungs": rungs}
    out.update({str(r["strategy"]): r for r in judge_final._rows(data / RESULTS)})
    return dict(sorted(out.items()))


def _rung(name: str, answer: list[Any]) -> str:
    """One rung's words: its figure against its mark, or that none was kept or could be read."""
    _, figure, mark = answer
    if mark is None:
        return f"{name} (figure not kept)"
    said = "nothing to read" if figure is None else f"{figure:.4g}"
    return f"{name} {said} ({RUNG_WORDS.get(name, 'mark')} {mark:.4g})"


def line(row: Mapping[str, Any]) -> str:
    """One strategy's plain line: its verdict, the rungs it failed on, then those it passed."""
    failed = [_rung(n, a) for n, a in row["rungs"].items() if not a[0]]
    passed = [_rung(n, a) for n, a in row["rungs"].items() if a[0]]
    return (
        f"{row['strategy']}: {str(row['verdict']).upper()}"
        f"; FAILED ON {', '.join(failed) or 'no rung'}; passed {', '.join(passed) or 'no rung'}"
        f"; judged {str(row['judged'])[:10]}, ladder {str(row.get('ladder') or 'not kept')[:12]}"
    )


def table(rows: Mapping[str, Mapping[str, Any]]) -> tuple[str, ...]:
    """A line a strategy, then how many got each verdict and how each rung answered them."""
    verdicts = Counter(str(r["verdict"]) for r in rows.values())
    yes, no = Counter[str](), Counter[str]()
    for row in rows.values():
        for name, answer in row["rungs"].items():
            (yes if answer[0] else no)[name] += 1
    counts = ", ".join(f"{n} {v}" for v, n in sorted(verdicts.items())) or "none"
    rungs = ", ".join(f"{n} {yes[n]} yes {no[n]} no" for n in sorted(yes | no))
    return (
        *map(line, rows.values()),
        f"RESULTS {len(rows)} strategies: {counts}",
        f"RUNGS {rungs or 'none asked'}",
    )


def main(argv: list[str], data: Path) -> int:
    """Print the table, or one strategy's line; a name with no answer kept is refused by name."""
    rows = newest(data)
    if argv and argv[0] not in rows:
        sys.stdout.write(f"refused: {argv[0]} has no answer kept\n")
        return 1
    said = (line(rows[argv[0]]),) if argv else table(rows)
    sys.stdout.write("\n".join(said) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], Path(os.environ["KESTREL2_DATA"])))
