"""answers_start - THE RUNGS' KNOWN ANSWERS, STARTED BY THE DESK ITSELF (RB-067): the first round
from 06:00 to 08:00 on a UK clock each day starts `python -m lab.known_answers` on its own and does
not wait for it, so the 07:15 pre-flight has last night's prices to read a run of. The day it
last started is kept in the desk's records; what the run says of its own failure is in the log
beside it."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, time
from pathlib import Path

from desk import venues
from desk.running_notes import TROUBLE, Desk, _note

FROM, UNTIL = time(6), time(8)  #: on a UK clock, the run is kept before the 07:15 pre-flight
STARTED, LOG = "known_answers.started", "known_answers.log"  #: in the desk's records
#: on Windows no window, and no Ctrl-C of the round's own reaches it
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
FLAGS |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)


def start(root: Path, now: datetime) -> None:
    """Start the day's run if it is owed. A start that fails raises and is owed still."""
    local, kept = venues.uk_time(now), root / STARTED
    day = local.date().isoformat()
    if not FROM <= local.time() < UNTIL:
        return
    if kept.exists():
        with kept.open(encoding="utf-8") as was:
            if was.read(len(day)) == day:
                return
    root.mkdir(parents=True, exist_ok=True)
    kept.write_text(day, encoding="utf-8")  #: first: a record that cannot be kept starts nothing
    try:
        with (root / LOG).open("w", encoding="utf-8") as log:
            subprocess.Popen(  # noqa: S603 - this Python, on a module of the desk's own code
                [sys.executable, "-m", "lab.known_answers"],
                cwd=Path(__file__).parents[1],
                env=os.environ | {"KESTREL2_DATA": str(root.parent)},
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                creationflags=FLAGS,
                start_new_session=True,
            )
    except OSError as failed:
        try:
            kept.unlink(missing_ok=True)
        except OSError as stuck:  # the start's own cause stays in the words the operator is told
            raise OSError(f"{failed}; its day's record could not be cleared: {stuck}") from failed
        raise


def evening(desk: Desk, now: datetime) -> None:
    """A step's part, on every round (the name is the step's): a real desk alone (a rehearsal and
    a pretend day have no clock), and a start that fails is noted, for him to be told, and stops
    nothing."""
    if not desk.clock:
        return
    try:
        start(desk.root, now)
    except OSError as failed:
        _note(desk.root, now, f"{TROUBLE} known answers", f"they did not start: {failed}")
