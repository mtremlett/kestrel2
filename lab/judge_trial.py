"""judge_trial - WHO MAY HAVE A PAPER TICKET, AND AT WHAT SIZE: `passed` at the desk's own size, and
`on_trial` at one share a line, a machinery test like the zoo.

On trial (RB-382, his 21 Dec words in docs/DECISIONS.md) is a kept answer PAPER TRIAL that luck
alone refused, its luck figure at or over the strategy's own mark and short only of the one raised
by how many rules were tried; years and chance refuse nothing on paper (RB-504, RB-505). A paper
trial the walk or survival refused, or one short of its own mark, is told as before and gets no
ticket. Both read an answer only from the ladder as it is now, its pass rates counted; no mark and
no verdict is made here.

`open_last_year` is the one way past the seal on the last year of prices (RB-588): for a strategy
that ladder passed, once, written down first."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from lab import (
    history_bars,
    judge_catalogue,
    judge_counted,
    judge_final,
    judge_results,
    judge_rung_luck,
    ladder,
)

OWN_MARK = dict(judge_rung_luck.LUCK.marks)["mark"]  #: luck's mark for one rule judged alone
OPENED = Path("judge", "opened")  #: a file a strategy whose last year was opened, under the data


class VaultSeen(ValueError):
    """A strategy's second look at the sealed last year, refused by name."""


class NotEarned(ValueError):
    """The last year asked for a strategy the ladder as it is now has not passed."""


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
    """None but luck refused, years and chance left out, at a figure that clears its own mark."""
    told = (judge_final.LUCK, *judge_final.TOLD_ON_PAPER)
    if any(not answer[0] for name, answer in rungs.items() if name not in told):
        return False
    figure = rungs[judge_final.LUCK][1]
    return figure is not None and float(figure) >= OWN_MARK


def on_trial(data: Path) -> tuple[str, ...]:
    """The strategies on paper trial by their own merit: one share a line."""
    trial = _said(data, judge_final.Verdict.PAPER_TRIAL)
    return tuple(name for name, row in trial.items() if _own_merit(row["rungs"]))


def open_last_year(data: Path, strategy: str, at: datetime) -> history_bars.Daily:
    """The prices with their last year, for one strategy's one run. Its name, the day, the ladder's
    code mark and the days opened are written, in a file only one run can make, before the door is
    given, so a run that dies has spent it: a second asking, under any code, raises `VaultSeen`."""
    path = data / OPENED / f"{quote(strategy, safe=' ')}.json"
    if path.exists():
        raise VaultSeen(_seen(strategy, path))
    if strategy not in passed(data):
        raise NotEarned(f"{strategy}: the ladder as it is now has not passed it, counted")
    first, code = history_bars.SEALED_TO + timedelta(1), judge_counted.mark()
    row = {"strategy": strategy, "opened": at.isoformat(), "code": code}
    row |= {"from": first.isoformat(), "to": ladder.END.isoformat()}
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")
    except FileExistsError as beaten:  #: another run opened it since it was looked for
        raise VaultSeen(_seen(strategy, path)) from beaten
    return history_bars.Daily(history_bars.database(data))


def _seen(strategy: str, path: Path) -> str:
    said = path.read_text(encoding="utf-8").strip()  # bounded: one row, written once
    return f"{strategy}: its last year was opened once already: {said}"
