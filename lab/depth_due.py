"""depth_due - WHEN THE NIGHT ASKS HOW FAR BACK PRICES GO (RB-1035). Apart from `lab.depth`, which
reads the ladder's folds: the research list imports this one, and must not reach the ladder."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from datetime import date, datetime
from http.client import HTTPException
from pathlib import Path

DEPTH_FILE = "depth.json"
#: a kept answer older than this is asked again by the night
DEPTH_DAYS = 30


def _fresh(kept: Path, day: date) -> bool:
    """Whether an answer is kept, not too old, in which the broker, if asked, told a first day.
    One that cannot be read is not kept."""
    try:
        record = json.loads(kept.read_text("utf-8"))  # bounded: one asking
        asked = datetime.fromisoformat(record["asked"]).date()
        broker = [a["first"] for a in record.get("answers", []) if a["source"] == "ibkr"]
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return False
    return (day - asked).days <= DEPTH_DAYS and (not broker or any(broker))


def command(home: Path) -> int:
    """`python -m lab.depth` run by itself, so this import graph never reaches it; what it said
    when it did not exit 0 is the fault."""
    run = subprocess.run(
        [sys.executable, "-m", "lab.depth"],
        env={**os.environ, "KESTREL2_DATA": str(home)},
        capture_output=True,
        text=True,
        check=False,
    )
    if run.returncode:
        raise RuntimeError((run.stderr.strip().splitlines() or [f"exit {run.returncode}"])[-1])
    return 0


def nightly(home: Path, day: date, ask: Callable[[Path], int] | None) -> str:
    """The night's question, only when no fresh answer is kept; what could not be asked is said
    in the night's words and stops nothing."""
    kept, missed = home / DEPTH_FILE, "; how far back prices go: "
    try:
        if ask is None or _fresh(kept, day):
            return ""
        if ask(home):
            return f"{missed}not asked tonight: a desk round runs"
        return "" if _fresh(kept, day) else f"{missed}the broker told no first day"
    except (OSError, HTTPException, LookupError, RuntimeError, ValueError) as fault:
        return f"{missed}not asked tonight: {fault}"
