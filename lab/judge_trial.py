"""judge_trial - WHO MAY HAVE A PAPER TICKET, AND AT WHAT SIZE: `passed` at the desk's own size, and
`on_trial` at one share a line, a machinery test like the zoo.

On trial (his 23 Dec words, O738, in docs/DECISIONS.md) is every kept answer PAPER TRIAL, the best
ten by luck's figure: the door's own tests are the judge's (`judge_final`).

Both read an answer only from the ladder as it is now,
its pass rates counted; no mark and no verdict is made here.

`open_last_year` is the one way past the seal on the last year of prices (RB-588): for a strategy
that ladder passed, once, written down first. `passed`, the A-GATE's count and promotion take no
strategy until that one run has passed there too (`last_years`); a paper trial does not need it."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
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
from lab.judge_holdings import AT_MONTH_ENDS_TAIL

OWN_MARK = dict(judge_rung_luck.LUCK.marks)["mark"]  #: luck's mark for one rule judged alone
MOST_TRIALS = 10  #: paper trials run at once
OPENED = Path("judge", "opened")  #: a file a strategy whose last year was opened, under the data
YEAR_SAID = ".answer.json"  #: beside it, what the one run on that year said
PASSED = judge_final.Verdict.PASSED.value
YEAR_REFUSED = "refused by "  #: how the board's row says a refusal, each refusing rung after it
OTHER_LADDER = "passed by another ladder"  #: told of a pass given under another code mark: no pass


class VaultSeen(ValueError):
    """A strategy's second look at the sealed last year, refused by name."""


class NotEarned(ValueError):
    """The last year asked for a strategy the ladder as it is now has not passed."""


def sound(data: Path) -> dict[str, dict[str, Any]]:
    """Each strategy's newest full answer kept in `data`, only those the ladder as it is now gave
    and both keepers agree on; none at all while that ladder's pass rates are not counted, and
    never a machinery test's (`judge_catalogue.machinery_test`) or a month-end form's of the four,
    which have no paper standing."""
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
        and not name.endswith(AT_MONTH_ENDS_TAIL)
    }


def _said(data: Path, verdict: judge_final.Verdict) -> dict[str, dict[str, Any]]:
    return {n: row for n, row in sound(data).items() if row["verdict"] == verdict.value}


def passed(data: Path) -> tuple[str, ...]:
    """The strategies every rung passed, on the sealed prices and on their last year opened."""
    return seen_whole(data, _said(data, judge_final.Verdict.PASSED))


def on_trial(data: Path) -> tuple[str, ...]:
    """The strategies on paper trial, one share a line: every kept answer PAPER TRIAL, the best
    `MOST_TRIALS` by luck's figure (his 23 Dec, O738), and those passed whose last year is not
    seen or gave no answer; none that its last year refused, by any ladder. One that may have no
    ticket whatever its prices say (`judge_ticket.barred`) is named with them, its reason told by
    the hand-off, and takes none of the places."""
    from lab import judge_ticket  #: it reads this module

    trial = _said(data, judge_final.Verdict.PAPER_TRIAL)
    best = sorted(trial, key=lambda n: -float(trial[n]["rungs"][judge_final.LUCK][1] or 0.0))
    years = last_years(data)
    sealed = set(_said(data, judge_final.Verdict.PASSED)) - set(passed(data))
    left = [n for n in best if not years.get(n, "").startswith(YEAR_REFUSED)]
    barred = {n for n in left if judge_ticket.barred(n)}
    places = [n for n in left if n not in barred][:MOST_TRIALS]
    open_ = [n for n in left if n in barred or n in places]
    seen = [n for n in sorted(sealed) if not years.get(n, "").startswith(YEAR_REFUSED)]
    return (*open_, *seen)


def _opening(data: Path, strategy: str) -> Path:
    """The file that says a strategy's last year of this window was opened: one a window, so a
    moved end is a new year to look at once. A file kept before windows were named is this
    window's when its end is."""
    name = quote(strategy, safe=" ")
    old = data / OPENED / f"{name}.json"
    if old.exists() and _end(old) == ladder.END.isoformat():
        return old
    return data / OPENED / f"{name}@{ladder.END.isoformat()}.json"


def last_years(data: Path) -> dict[str, str]:
    """What the ladder's one look at each strategy's last year said (`passed`, or its own words for
    any other answer), of this window alone: once its end moves there is a year not seen. A pass
    another ladder gave, or one kept with no code mark, reads `OTHER_LADDER`."""
    out = {}
    for path in sorted((data / OPENED).glob(f"*{YEAR_SAID}")):
        row = json.loads(path.read_text(encoding="utf-8"))  # bounded: one row, written once
        if row["to"] == ladder.END.isoformat():
            stale = row["said"] == PASSED and row.get("code") != judge_counted.mark()
            out[str(row["strategy"])] = OTHER_LADDER if stale else str(row["said"])
    return out


def seen_whole(data: Path, names: Iterable[str]) -> tuple[str, ...]:
    """THE LOCK on every door to real money: the names whose last year was opened and passed by the
    ladder as it is now, its pass rates counted; none while they are not."""
    years = last_years(data) if judge_counted.standing(data).proven else {}
    return tuple(name for name in names if years.get(name) == PASSED)


def answer_last_year(data: Path, strategy: str, said: str, at: datetime) -> None:
    """Keep what the one run on the opened year `said`, once: the first answer stands, and there is
    none for a year never opened."""
    opening = _opening(data, strategy)
    if not opening.exists():
        raise NotEarned(f"{strategy}: its last year was never opened, so it has no answer")
    row = {"strategy": strategy, "said": said, "at": at.isoformat(), "code": judge_counted.mark()}
    row |= {"to": ladder.END.isoformat()}
    try:
        with opening.with_suffix(YEAR_SAID).open("x", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")
    except FileExistsError as twice:
        raise VaultSeen(f"{strategy}: its last year was answered once already") from twice


def open_last_year(
    data: Path,
    strategy: str,
    at: datetime,
    lacking: Callable[[history_bars.Daily], str | None] = lambda _: None,
) -> history_bars.Daily:
    """The prices with their last year, for one strategy's one run. Its name, the day, the ladder's
    code mark and the days opened are written, in a file only one run can make, before the door is
    given, so a run that dies has spent it: a second asking, under any code, raises `VaultSeen`. A
    store `lacking` part of that year, as the caller words it, is refused first, no look spent."""
    path = _opening(data, strategy)
    if path.exists():
        raise VaultSeen(_seen(strategy, path))
    if strategy not in _said(data, judge_final.Verdict.PASSED):
        raise NotEarned(f"{strategy}: the ladder as it is now has not passed it, counted")
    door = history_bars.Daily(history_bars.database(data))
    if why := lacking(door):
        raise NotEarned(f"{strategy}: {why}")
    first, code = history_bars.SEALED_TO + timedelta(1), judge_counted.mark()
    row = {"strategy": strategy, "opened": at.isoformat(), "code": code}
    row |= {"from": first.isoformat(), "to": ladder.END.isoformat()}
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")
    except FileExistsError as beaten:  #: another run opened it since it was looked for
        raise VaultSeen(_seen(strategy, path)) from beaten
    return door


def _seen(strategy: str, path: Path) -> str:
    said = path.read_text(encoding="utf-8").strip()  # bounded: one row, written once
    return f"{strategy}: its last year was opened once already: {said}"


def _end(path: Path) -> str:
    """The end of the window a kept opening was for."""
    return str(json.loads(path.read_text(encoding="utf-8"))["to"])  # bounded: one row, written once
