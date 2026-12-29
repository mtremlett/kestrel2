"""halting_replay - EVERY CHECK THAT CAN HALT BUYING, ASKED OF REAL SESSIONS BEFORE IT MERGES
(RB-361). On 21 Dec 2026 the price canary met real data for the first time in the live 07:15
pre-flight and halted buying on a false red.

    python -m lab.halting_replay             each check's answer for each of the store's last 20
                                             held sessions; 1 if a RED has no reason in the record
    python -m lab.halting_replay --record    the same, and the answers written to the record

The desk's own check is run, not a copy, as the pre-flight of the next trading morning would
run it. The store is opened read only. A record or an order test is read as it stood that
morning, from a copy in a temporary folder; the canary reads the prices as the store holds them
now. The record (lab/halting_replays.json) holds each day's answer and the reason for each RED,
never a price: this repository is public. A check whose code has changed loses its reasons, so
each RED is explained again."""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from desk import audit, bars, collector, command, listing, venues
from desk import conformance_tape as runs
from desk.lines import TRADED
from desk.running_notes import VENUES
from desk.store import AGREE

#: the answers kept, by check and day
KEPT_ANSWERS = Path(__file__).with_name("halting_replays.json")
LAST_HELD = 20  #: how many of the store's last held sessions a check answers for
AT = time(7, 15)  #: the pre-flight's hour, UK clock
GREEN, RED, UNKNOWN = "GREEN", "RED", "UNKNOWN"  #: fine, would halt buying, not ready (no halt)
#: The halting checks with no dated past to replay, each with why. The guard holds this list.
LIVE_ONLY = {
    command.PHONE: "a message delivered now; a past morning's cannot be sent again",
    command.THE_CODE: "the code folder's state now; no past morning's is kept",
    command.SUMS: "the databases' files whole now; no past morning's files are kept",
}


def _morning(session: date) -> datetime:
    """The pre-flight after a session: AT on the next day any venue trades, in UTC."""
    after = (session + timedelta(n) for n in range(1, 15))
    day = next(d for d in after if any(venues.sessions(v, d, d) for v in VENUES))
    return datetime.combine(day, AT, venues.zone("LSE", day)).astimezone(UTC)


def _record(file: str, data: Path, session: date) -> str:
    """A job record's check on the rows it held that morning: those up to the last one dated by
    then. A row with no date after it cannot be placed, so it is left out."""
    morning, rows, held = _morning(session), list[str](), 0
    with (data / command.RECORD_HOMES[file] / file).open(encoding="utf-8") as kept:
        for row in kept:
            rows.append(row)
            if when := command.RUN_AT.search(row):
                if datetime.fromisoformat(f"{when[1]}T{when[2]}").replace(tzinfo=UTC) > morning:
                    break
                held = len(rows)
    if not held:
        raise audit.Unknown(f"no row of {file} is dated by {morning:%Y-%m-%d %H:%M} UTC")
    with TemporaryDirectory() as folder:
        root = Path(folder) / command.ROOT
        root.mkdir()
        with (root.parent / command.RECORD_HOMES[file] / file).open("w", encoding="utf-8") as then:
            then.writelines(rows[:held])
        return command._fresh(root, file, morning)


def _order_test(data: Path, session: date) -> str:
    """The order test's check on the tapes there were that morning, by the time in their names."""
    morning, home = _morning(session), command.RECORD_HOMES["trades"]
    with TemporaryDirectory() as folder:
        then = Path(folder) / home
        then.mkdir(parents=True)
        for tape in (data / home).glob("trades-*-*-*.csv"):
            if "".join(tape.stem.split("-")[-2:]) <= f"{morning:%Y%m%d%H%M}":
                marks = (runs.tape_begun(tape), runs.tape_end(tape))
                for kept in (tape, *(mark for mark in marks if mark.exists())):
                    (then / kept.name).touch()
        return command._tested(Path(folder) / command.ROOT, morning.date())


@dataclass(frozen=True)
class Replay:
    """How a halting check is asked of a past session, and the code its answer rests on."""

    ask: Callable[[Path, date], str]
    code: Callable[[], tuple[Any, ...]]  #: its functions, the pre-flight's first, and its limits


#: Each halting check by its pre-flight name. A new one is added here, or the guard fails.
REPLAYS = {
    command.CANARY: Replay(
        lambda data, session: audit.canary(data, session),
        lambda: (
            audit.canary,
            audit._close_of,
            AGREE,
            collector.prices,
            collector._priced,
            listing.units,
        ),
    ),
    command.ORDER_TEST: Replay(_order_test, lambda: (command._tested, command._last)),
    command.QUALITY: Replay(
        partial(_record, dict(command.JOB_RECORDS)[command.QUALITY]),
        lambda: (
            command._fresh,
            command._record,
            command._run_at,
            command._unjudged,
            command._unchecked,
            command.CADENCE,
            command.NO_VERDICT.pattern,
        ),
    ),
}


def fingerprint(name: str) -> str:
    """The code and figures a check answers by, and what of it halts, as one short key."""
    code = REPLAYS[name].code()
    halts = [red for red in command.REDS if red.partition(":")[0] == name]
    parts = [
        inspect.getsource(x) if callable(x) else repr(x) for x in (*code, command.halts, halts)
    ]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:16]


def sessions(data: Path, now: datetime) -> tuple[date, ...]:
    """The last LAST_HELD days the store holds a traded line's bar of and whose next pre-flight
    has passed by `now`, oldest first."""
    held, since = set[date](), now.date() - timedelta(3 * LAST_HELD)
    for line in TRADED:
        try:
            held |= {bar.day for bar in bars.daily(data / bars.LIVE, line, since=since)}
        except LookupError:  # the store never held this line
            continue
    return tuple(sorted(day for day in held if _morning(day) <= now)[-LAST_HELD:])


def answer(name: str, data: Path, session: date) -> tuple[str, str]:
    """GREEN, RED if the desk's own rule halts buying on it, else UNKNOWN, and its words."""
    try:
        return GREEN, REPLAYS[name].ask(data, session)
    except command.NAMED as why:
        return RED if command.halts(name, why) else UNKNOWN, str(why)


def reasons(kept: dict[str, Any], name: str) -> dict[str, str]:
    """The reason written for each of a check's REDs, none if its code is not the code asked."""
    row = kept.get(name, {})
    return dict(row["reds"]) if row.get("code") == fingerprint(name) else {}


def replay(data: Path, now: datetime, kept: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    """Every check's answer for every session as lines to print, and as the record to keep; a RED
    with no reason in `kept` has an empty one."""
    days, said, record = sessions(data, now), list[str](), dict[str, Any]()
    for name in REPLAYS:
        given, known = {day: answer(name, data, day) for day in days}, reasons(kept, name)
        said += [f"{name} {day} {state}: {words[:300]}" for day, (state, words) in given.items()]
        reds = {str(d): known.get(str(d), "") for d, (state, _) in given.items() if state == RED}
        said += [f"{name} {day} RED NOT EXPLAINED" for day, why in reds.items() if not why.strip()]
        states = {str(day): state for day, (state, _) in given.items()}
        record[name] = {"code": fingerprint(name), "answers": states, "reds": reds}
    said += [f"{name} not replayed: {why}" for name, why in LIVE_ONLY.items()]
    return said, record


def faults(record: dict[str, Any]) -> list[str]:
    """What is missing of the record, in words, for every check the pre-flight can halt on."""
    wrong = list[str]()
    for name in dict.fromkeys(red.partition(":")[0] for red in command.REDS):
        if name in LIVE_ONLY:
            continue
        if name not in REPLAYS or name not in record:
            wrong.append(f"{name}: no recorded replay answer")
            continue
        row = record[name]
        if row["code"] != fingerprint(name):
            wrong.append(f"{name}: its code is not the code the replay asked")
        if len(row["answers"]) < LAST_HELD:
            wrong.append(f"{name}: {len(row['answers'])} sessions answered of {LAST_HELD}")
        if not {GREEN, RED} & set(row["answers"].values()):
            wrong.append(f"{name}: UNKNOWN on every session, so it has met no real data")
        reds = [day for day, state in row["answers"].items() if state == RED]
        wrong += [
            f"{name} {day}: RED with no reason written"
            for day in reds
            if not row["reds"].get(day, "").strip()
        ]
    return wrong


def recorded(path: Path = KEPT_ANSWERS) -> dict[str, Any]:
    """The record as kept, empty if there is none."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as kept:
        return dict(json.load(kept))


def _written(record: dict[str, Any]) -> str:
    """The record as text: a line for each check's code, its answers and its reasons."""
    checks = (
        f"{json.dumps(name)}: {{\n"
        + ",\n".join(f" {json.dumps(key)}: {json.dumps(held)}" for key, held in row.items())
        + "\n}"
        for name, row in record.items()
    )
    return "{\n" + ",\n".join(checks) + "\n}\n"


def main(argv: list[str], data: Path, now: datetime, path: Path = KEPT_ANSWERS) -> int:
    """Print every answer, keep them if asked, and give 1 while anything of them is missing."""
    if argv not in ([], ["--record"]):
        sys.stdout.write("usage: python -m lab.halting_replay [--record]\n")
        return 2
    said, record = replay(data, now, recorded(path))
    if argv:
        with path.open("w", encoding="utf-8", newline="\n") as kept:
            kept.write(_written(record))
    wrong = faults(record)
    sys.stdout.write("\n".join([*said, *(f"REFUSED {what}" for what in wrong)]) + "\n")
    return int(bool(wrong))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)))
