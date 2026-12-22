"""judge_trial - WHO MAY HAVE A PAPER TICKET, AND AT WHAT SIZE: `passed` at the desk's own size, and
`on_trial` at one share a line, a machinery test like the zoo.

On trial (RB-382, his 21 Dec words in docs/DECISIONS.md) is a kept answer PAPER TRIAL that luck
alone refused, its luck figure at or over the strategy's own mark and short only of the one raised
by how many rules were tried. A paper trial the walk or survival refused, or one short of its own
mark, is told as before and gets no ticket. Both read an answer only from the ladder as it is now,
its pass rates counted; no mark and no verdict is made here."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from lab import judge_catalogue, judge_counted, judge_final, judge_results, judge_rung_luck

OWN_MARK = dict(judge_rung_luck.LUCK.marks)["mark"]  #: luck's mark for one rule judged alone


def sound(data: Path) -> dict[str, dict[str, Any]]:
    """Each strategy's newest full answer kept in `data`, only those the ladder as it is now gave
    and both keepers agree on; none at all while that ladder's pass rates are not counted, and
    never a machinery test's (`judge_catalogue.machinery_test`), which has no paper standing."""
    ladder = judge_counted.standing(data)
    if not ladder.proven:
        return {}
    rows = judge_final._rows(data / judge_final.VERDICTS)
    final = {str(row["strategy"]): row["verdict"] for row in rows}
    full = {str(row["strategy"]): row for row in judge_final._rows(data / judge_results.RESULTS)}
    return {
        name: row
        for name, row in full.items()
        if row["ladder"] == ladder.ladder
        and row["verdict"] == final.get(name)
        and not judge_catalogue.machinery_test(name)
    }


def _said(data: Path, verdict: judge_final.Verdict) -> dict[str, dict[str, Any]]:
    return {n: row for n, row in sound(data).items() if row["verdict"] == verdict.value}


def passed(data: Path) -> tuple[str, ...]:
    """The strategies every rung passed."""
    return tuple(_said(data, judge_final.Verdict.PASSED))


def _own_merit(rungs: Mapping[str, Any]) -> bool:
    """Luck alone refused, at a figure that clears the strategy's own mark."""
    if [name for name, answer in rungs.items() if not answer[0]] != [judge_final.LUCK]:
        return False
    figure = rungs[judge_final.LUCK][1]
    return figure is not None and float(figure) >= OWN_MARK


def on_trial(data: Path) -> tuple[str, ...]:
    """The strategies on paper trial by their own merit: one share a line."""
    trial = _said(data, judge_final.Verdict.PAPER_TRIAL)
    return tuple(name for name, row in trial.items() if _own_merit(row["rungs"]))
