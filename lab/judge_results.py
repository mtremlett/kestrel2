"""judge_results - EVERY STRATEGY'S ANSWER, RUNG BY RUNG, KEPT AND READ BACK AS ONE TABLE.

`python -m lab.judge_results` prints a line a strategy: its verdict, each rung it failed on with
its figure against that rung's mark, then each it passed; `python -m lab.judge_results "<name>"`
one strategy alone. The board keeps a row here as it answers each strategy; an answer kept before
this file reads its yes and no from the final judge's own rows, its figures said as not kept.
A figure is what the rung itself compares, read again and told: it judges nothing. A catalogue
rule was judged on the ten-fund mix, so its answer is told and counted as unproven (RB-1159)."""

from __future__ import annotations

import calendar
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
    card_board,
    card_freeze,
    grid_queue,
    judge,
    judge_board_crash,
    judge_book,
    judge_catalogue,
    judge_catalogue_tries,
    judge_costs,
    judge_counted,
    judge_final,
    judge_rung_alive,
    judge_rung_chance,
    judge_rung_command,
    judge_rung_crash,
    judge_rung_market,
    judge_rung_span,
    judge_rung_stress,
    judge_tries,
    judge_years,
)
from lab.judge_final import MARKET
from lab.judge_holdings import Holdings
from lab.judge_rung import BOOK_PENCE, Rung
from lab.judge_rung_survival import MIN_GAIN
from lab.judge_strategies import OTHER_FOUR

RESULTS = Path("judge", "rungs.jsonl")  #: each answer with its figures, under KESTREL2_DATA
Marks = Mapping[str, float]
Figure = tuple[float | None, float]  #: what the rung read (None: nothing to read), and its mark


def _span(h: Holdings, marks: Marks) -> Figure:
    return float(judge_rung_span.lacked(h)), marks["lacked"]


def _costs(h: Holdings, marks: Marks) -> Figure:
    read = judge_costs.read(h.closes, h.held(), BOOK_PENCE, judge_book.Costs(), how=h.how)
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
    return float(1 - judge_rung_stress.worst(h.whole)), marks["most"]


def _alive(h: Holdings, marks: Marks) -> Figure:
    return float(judge_rung_alive.stopped(h, dict(marks))), 0.0


def _command(h: Holdings, marks: Marks) -> Figure:
    return float(len(judge_rung_command.refused(h))), marks["refused"]


def _chance(h: Holdings, marks: Marks) -> Figure:
    return judge_rung_chance.beaten(h), marks["beaten"]


def _market(h: Holdings, marks: Marks) -> Figure:
    """What is left after SPY and every fund it held, in errors from nothing."""
    got = judge_rung_market.left(h)
    return None if got is None else got[0], max(marks["left"], judge_rung_market.REAL_MONEY)


def _crash(h: Holdings, marks: Marks) -> Figure:
    """The worst named crash's cost; none when one could not be tested and no other refused."""
    book = judge_board_crash.traded(h)  #: the very book the board asks
    named = judge_board_crash.named(h.whole.days, h.whole.warm)  #: every crash held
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
    "crash": _crash,
}
RUNG_WORDS = {
    "span": "sessions its funds lack, at most",
    "costs": "pence a day at double costs, over",
    "luck": "errors above nothing, at least",
    "years": "errors in the last five years, over",
    "survival": "errors, at least",
    "stress": "worst five-day fall held, at most",
    "alive": "funds that stopped moving, at most",
    "walk": "errors on years not chosen on, at least",
    "command": "funds refused, on prices with dividends added back, at most",
    "chance": "share of shuffled histories beaten, over",
    "market": "errors left beyond the market, at least",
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


def told(h: Holdings) -> dict[str, float]:
    """After costs, as a share of the account a year: the strategy's gain, half of it (what the
    survival question sizes on), the gain of its own funds bought in equal parts on the first day
    and never traded, and the gain of its own beyond the market and those funds."""
    years = max((h.days[-1] - h.days[0]).days, 1) / 365.25
    equity = h.book(BOOK_PENCE, judge_book.Costs()).equity
    gain = (equity[-1] / equity[0] - 1) / years
    own = (h.held() > 0).any(axis=0)
    own[-1] = not own[:-1].any()  #: no other fund held: its funds are the cash fund
    grown = h.closes[-1, own] / h.closes[0, own] - 1
    beyond = judge_rung_market.left(h)
    return {
        "gain": gain,
        "half": gain / 2,
        "holding": float(grown.mean()) / years,
        "beyond": 0.0 if beyond is None else beyond[1],
    }


def aged(judged: str, day: date) -> bool:
    """Whether an answer of `judged` was given more than three calendar months before `day`."""
    year, month = divmod(day.year * 12 + day.month - 4, 12)
    last = calendar.monthrange(year, month + 1)[1]
    return date.fromisoformat(judged[:10]) < date(year, month + 1, min(day.day, last))


def keep(
    data: Path,
    strategy: str,
    verdict: str,
    rungs: dict[str, list[object]],
    judged: date,
    code: str,
    gain: Mapping[str, object] | None = None,
) -> bool:
    """THE ONE WRITER of `RESULTS`: one line a strategy's answer under the ladder's `code` mark,
    written only when it says something new or the one kept has `aged`; True when written. A
    faithful card's row is kept with its own mark, so an answer is never read for a row
    changed since."""
    path = data / RESULTS
    row = {"strategy": strategy, "verdict": verdict, "rungs": rungs, "ladder": code}
    if gain is not None:
        row["told"] = dict(gain)
    if strategy in card_board.names():
        row["row"] = card_freeze.mark(strategy)
    mine = [old for old in judge_final._rows(path) if old["strategy"] == strategy]
    same = bool(mine) and {k: mine[-1].get(k) for k in row} == row
    if same and not aged(str(mine[-1]["judged"]), judged):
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


def _gain(row: Mapping[str, Any]) -> str:
    """The gain a year, half of it and holding the same funds, or that it was not kept."""
    one = row.get("told")
    if not one:
        return "gain not kept"
    return (
        f"gain a year {one['gain']:.1%}, half {one['half']:.1%}, "
        f"holding its funds {one['holding']:.1%}" + f"; {one.get('evidence', '')}".rstrip("; ")
    )


def _from_mix(name: str) -> bool:
    """Whether a kept answer is a catalogue rule's: judged on the ten funds, not its own market.
    A machinery test is none of the book's: its own label says it is not evidence."""
    ours = name in OTHER_FOUR or judge_catalogue.machinery_test(name)
    return not ours and judge_catalogue.lacks(name) is None


def _verdict(row: Mapping[str, Any]) -> str:
    """The verdict as told; the kept row, which the paper desk reads, is left as it is."""
    unproven = judge_final.Verdict.UNPROVEN.value
    return unproven if _from_mix(str(row["strategy"])) else str(row["verdict"])


def _doubt(row: Mapping[str, Any], ladder: judge_counted.Standing) -> str:
    """Why a kept pass or trial is not told as it was given (RB-1270); "" when it is, or is
    neither."""
    given = (judge_final.Verdict.PASSED.value, judge_final.Verdict.PAPER_TRIAL.value)
    if _verdict(row) not in given:
        return ""
    if row.get("ladder") != ladder.ladder:
        return "given by another ladder"
    return "; ".join(filter(None, (ladder.why, ladder.unvalidated)))


def line(row: Mapping[str, Any], ladder: judge_counted.Standing) -> str:
    """One strategy's plain line: its verdict, the rungs it failed on, then those it passed."""
    failed = [_rung(n, a) for n, a in row["rungs"].items() if not a[0]]
    passed = [_rung(n, a) for n, a in row["rungs"].items() if a[0]]
    said = _verdict(row).upper()
    if doubt := _doubt(row, ladder):
        said = f"UNVALIDATED, answered {said} then: {doubt}"
    mix = " (judged on the ten-fund mix, not on its author's market)"
    return (
        f"{row['strategy']}: {said}{mix * _from_mix(str(row['strategy']))}"
        f"; FAILED ON {', '.join(failed) or 'no rung'}; passed {', '.join(passed) or 'no rung'}"
        f"; {_gain(row)}; judged {str(row['judged'])[:10]}"
        f", ladder {str(row.get('ladder') or 'not kept')[:12]}"
    ) + judge_catalogue.label(str(row["strategy"]))


def table(rows: Mapping[str, Mapping[str, Any]], ladder: judge_counted.Standing) -> tuple[str, ...]:
    """A line a strategy, then how many got each verdict and how each rung answered them."""
    verdicts = Counter(
        "unvalidated" if _doubt(row, ladder) else _verdict(row) for row in rows.values()
    )
    yes, no = Counter[str](), Counter[str]()
    for row in rows.values():
        for name, answer in row["rungs"].items():
            (yes if answer[0] else no)[name] += 1
    counts = ", ".join(f"{n} {v}" for v, n in sorted(verdicts.items())) or "none"
    rungs = ", ".join(f"{n} {yes[n]} yes {no[n]} no" for n in sorted(yes | no))
    return (
        *(line(row, ladder) for row in rows.values()),
        f"RESULTS {len(rows)} strategies: {counts}",
        f"RUNGS {rungs or 'none asked'}",
    )


def candidates(rows: Mapping[str, Mapping[str, Any]], tries: int) -> tuple[float, tuple[str, ...]]:
    """The false discovery mark over every strategy tried (`judge_tries.found`), never under the
    market rung's least, and the strategies picked by it, best first: what each has left beyond the
    market clears it and is worth having, and no other rung that votes refused it. A pick opens no
    door and a miss shuts none: real money asks one fixed bar, whatever was tried (O835, O860)."""
    left = {n: r["rungs"][MARKET][1] for n, r in rows.items() if r["rungs"].get(MARKET)}
    read = {n: float(figure) for n, figure in left.items() if figure is not None}
    mark = max(judge_rung_market.REAL_MONEY, judge_tries.found(read.values(), tries))
    quiet = {*judge_final.LABELS, judge_final.SURVIVAL, MARKET}

    def stands(name: str) -> bool:
        row = rows[name]
        others = all(a[0] for rung, a in row["rungs"].items() if rung not in quiet)
        luck = row["rungs"].get(judge_final.LUCK, (False, None))[1]  #: none: unread or too good
        own = (row.get("told") or {}).get("beyond", 0.0)
        return others and luck is not None and own >= MIN_GAIN

    best = sorted(read, key=lambda name: (-read[name], name))
    return mark, tuple(name for name in best if read[name] >= mark and stands(name))


def picked(rows: Mapping[str, Mapping[str, Any]], ladder: judge_counted.Standing) -> str:
    """The candidates in words, with their mark, the count of tries it is read from, and the
    bar. A find of the search is none of them and moves no mark here."""
    rows = {n: r for n, r in rows.items() if not n.startswith(grid_queue.FIND_HEAD)}
    tries = max(judge_catalogue_tries.ledger(), len(rows))
    mark, best = candidates(rows, tries)
    names = [name for name in best if not _doubt(rows[name], ladder)]
    return (
        f"CANDIDATES {len(names)} at {mark:.2f} errors beyond the market (false discovery over "
        f"{tries} tried; real money asks {judge_rung_market.REAL_MONEY:.2f}, whatever was tried): "
        + (", ".join(names) or "none")
    )


def main(argv: list[str], data: Path) -> int:
    """Print the table, or one strategy's line; a name with no answer kept is refused by name."""
    rows = newest(data)
    if argv and argv[0] not in rows:
        sys.stdout.write(f"refused: {argv[0]} has no answer kept\n")
        return 1
    ladder = judge_counted.standing(data)
    one = [line(rows[name], ladder) for name in argv[:1]]
    said = one or (*table(rows, ladder), picked(rows, ladder))
    sys.stdout.write("\n".join(said) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], Path(os.environ["KESTREL2_DATA"])))
