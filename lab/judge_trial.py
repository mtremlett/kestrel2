"""judge_trial - WHO MAY HAVE A PAPER TICKET, AND AT WHAT SIZE: `passed` at the desk's own size, and
`on_trial` at one share a line, a machinery test like the zoo.

On trial is every kept answer PAPER TRIAL (his 21 Dec rulings, RB-407 in docs/DECISIONS.md: "luck
sets paper size not entry", survival the size "for one-share paper trials"): luck or chance short of
its mark but over the trial's floor, or survival refusing at a size it names. One share a line, and
nothing larger until every rung, survival with them, passes. Both read an answer only from the
ladder as it is now, its pass rates counted; no mark and no verdict is made here."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from lab import judge_counted, judge_final, judge_results, judge_rung_luck

OWN_MARK = dict(judge_rung_luck.LUCK.marks)["mark"]  #: luck's mark for one rule judged alone


def sound(data: Path) -> dict[str, dict[str, Any]]:
    """Each strategy's newest full answer kept in `data`, only those the ladder as it is now gave
    and both keepers agree on; none at all while that ladder's pass rates are not counted."""
    ladder = judge_counted.standing(data)
    if not ladder.proven:
        return {}
    rows = judge_final._rows(data / judge_final.VERDICTS)
    final = {str(row["strategy"]): row["verdict"] for row in rows}
    full = {str(row["strategy"]): row for row in judge_final._rows(data / judge_results.RESULTS)}
    return {
        name: row
        for name, row in full.items()
        if row["ladder"] == ladder.ladder and row["verdict"] == final.get(name)
    }


def _said(data: Path, verdict: judge_final.Verdict) -> dict[str, dict[str, Any]]:
    return {n: row for n, row in sound(data).items() if row["verdict"] == verdict.value}


def passed(data: Path) -> tuple[str, ...]:
    """The strategies every rung passed."""
    return tuple(_said(data, judge_final.Verdict.PASSED))


def on_trial(data: Path) -> tuple[str, ...]:
    """The strategies on paper trial: one share a line."""
    return tuple(_said(data, judge_final.Verdict.PAPER_TRIAL))
