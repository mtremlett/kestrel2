"""answers_watch - DOES A RUNG NEED LOOKING AT? GREEN, LOOK, RED OR NOT RUN, DATED. (RB-385)

`python -m lab.answers_watch` reads the newest kept answer of every strategy the board has judged
and says a plain line a rung: how many it refused, and in capitals when it refused EVERY one or
passed every one. Its last line, alone with `morning`, is for the 07:15 read; exits: `LOOK_EXITS`.
RED: the last run of `lab.known_answers` found a PLANTED answer wrong, or a paper ticket's prices
stale. NOT RUN: no such run of the ladder as it is now in the last day. LOOK: a rung refused every
real strategy, which is no proof of a fault (RB-383), so nothing halts on it; its words say TELL on
the first day, when those rungs change and once a week, else when it was last told. Only `morning`
tells, so it alone keeps that. That line also counts the board's rungs whose planted rates are kept
for this ladder and names the rest, which moves no colour."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Iterator, Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from lab import judge_board, judge_counted, judge_final, judge_results, known_answers

#: rungs that read the ten funds and never the strategy: passing every one is right
READ_THE_FUNDS = frozenset({"span", "alive", "command"})
FRESH_FOR = timedelta(hours=24)  #: the check runs nightly: an older run is last night's missing
LOOK_EXITS = {
    "GREEN": 0,
    "RED": 1,
    "NOT RUN": 2,
    "LOOK": 3,
}  #: `main`'s exits; a crash is 1 as well
LOOKS_TOLD = Path("judge", "looks.jsonl")  #: the rungs to look at, each time they were told
LOOK_AGAIN = timedelta(days=7)
KEPT_RUNG_RATES = Path("judge", "rung_rates.jsonl")  #: each rung's planted rates, a row a count
Rows = Mapping[str, Mapping[str, Any]]


def _refused(rows: Rows) -> dict[str, tuple[int, int]]:
    """Each rung, by name: how many strategies it refused, of how many it was asked."""
    out = {}
    for rung in sorted({rung for row in rows.values() for rung in row["rungs"]}):
        said = [bool(row["rungs"][rung][0]) for row in rows.values() if rung in row["rungs"]]
        out[rung] = (said.count(False), len(said))
    return out


def told(rows: Rows, ladder: str) -> Iterator[str]:
    """How many strategies are read and how many of their answers the ladder as it is now gave (an
    answer from before a rung was mended still counts here), then each rung's line."""
    now = sum(row.get("ladder") == ladder for row in rows.values())
    yield f"{len(rows)} real strategies' newest answers read, {now} from the ladder as it is now"
    for rung, (no, asked) in _refused(rows).items():
        if no == asked:
            yield f"{rung}: REFUSED EVERY ONE of the {asked} it was asked"
        elif no:
            yield f"{rung}: refused {no} of {asked}"
        elif rung in READ_THE_FUNDS:
            yield f"{rung}: passed every one of {asked}, as it should: it reads the funds alone"
        else:
            yield f"{rung}: PASSED EVERY ONE of the {asked} it was asked"


def _measured(rows: list[dict[str, Any]], ladder: str) -> tuple[str, list[str]]:
    """The morning's words on the board's rungs with planted rates kept for this ladder, and a
    line of both figures for each; a rung's newest row is the one read."""
    kept = {row["rung"]: row for row in rows if row["ladder"] == ladder}
    asked = [rung.name for rung in judge_board.BOARD_RUNGS]
    lines = [
        f"{name} measured alone: refused {kept[name]['refuse'][0]} of {kept[name]['refuse'][1]}"
        f" planted to refuse, passed {kept[name]['pass'][0]} of {kept[name]['pass'][1]}"
        " planted to pass"
        for name in asked
        if name in kept
    ]
    missing = ", ".join(name for name in asked if name not in kept)
    words = f"{len(lines)} of {len(asked)} rungs measured alone"
    return words + (f", not measured: {missing}" if missing else ""), lines


def _looks(rows: Rows, before: list[dict[str, Any]], today: date) -> tuple[str, dict[str, Any]]:
    """The words for the rungs that refused every real strategy, none without one; and the row to
    keep once they are told, empty when there is nothing new to keep."""
    alike = {rung: asked for rung, (no, asked) in _refused(rows).items() if no == asked}
    last = before[-1] if before else {"rungs": [], "why": "", "told": today.isoformat()}
    since, why = today - date.fromisoformat(last["told"]), ""
    if [*alike] != last["rungs"]:
        why = "the rungs changed" if last["rungs"] else "the first day"
    elif since >= LOOK_AGAIN:
        why = "a week since it was told"
    row = {"rungs": [*alike], "why": why, "told": today.isoformat()} if why else {}
    if not alike:
        return "", row
    said = ", ".join(f"{rung} refused every one of {n}" for rung, n in alike.items())
    why = why or (last["why"] if not since else "")  #: read twice in a day, it says the same
    return f"look at real strategies' answers: {said} ({_tell(why, last['told'])})", row


def _tell(why: str, told: str) -> str:
    return f"TELL: {why}" if why else f"told {told}"


def planted(runs: list[dict[str, Any]], ladder: str, now: datetime) -> tuple[str, list[str]]:
    """GREEN, RED or NOT RUN by the planted books alone, then the last run's day and faults."""
    if not runs:
        return "NOT RUN", ["last run never"]
    last, ran = runs[-1], datetime.fromisoformat(runs[-1]["ran"])
    words = [f"last run {ran:%Y-%m-%d %H:%M} UTC"]
    faults = [
        fault if fault.startswith(known_answers.NOT_FRESH) else f"look at this rung: {fault}"
        for fault in last["faults"]
    ]
    if last["ladder"] != ladder:
        return "NOT RUN", [*words, "the ladder has changed since", *faults]
    if not timedelta(0) <= now - ran < FRESH_FOR:
        return "NOT RUN", [*words, *faults]
    return "RED" if faults else "GREEN", [*words, *faults]


def _kept(path: Path) -> list[dict[str, Any]]:
    return [dict(row) for row in judge_final._rows(path)]


def main(argv: list[str], data: Path, now: datetime | None = None) -> int:
    """The watch's lines on what is kept under `data`, or with `morning` the last alone."""
    if argv not in ([], ["morning"]):
        raise SystemExit(f"python -m lab.answers_watch [morning], not {' '.join(argv)}")
    now = now or datetime.now(UTC)
    rows, ladder = judge_results.newest(data), judge_counted.mark()
    state, words = planted(_kept(data / known_answers.KEPT_RUNS), ladder, now)
    look, new = _looks(rows, _kept(data / LOOKS_TOLD), now.date())
    if look:
        state = "LOOK" if state == "GREEN" else state
        words.append(look)
    measured, rates = _measured(_kept(data / KEPT_RUNG_RATES), ladder)
    words.append(measured)
    line = f"KNOWN ANSWERS {state}, " + "; ".join(words)
    sys.stdout.write("\n".join([*([] if argv else [*told(rows, ladder), *rates]), line]) + "\n")
    if argv and new:
        (data / LOOKS_TOLD).parent.mkdir(parents=True, exist_ok=True)
        with (data / LOOKS_TOLD).open("a", encoding="utf-8") as out:
            out.write(json.dumps(new) + "\n")
    return LOOK_EXITS[state]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], Path(os.environ["KESTREL2_DATA"])))
