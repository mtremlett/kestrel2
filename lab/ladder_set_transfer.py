"""ladder_set_transfer - set 2, the grid's transfer study, published from the file `lab/transfer.py`
wrote (PRE-REVIEW, never a verdict).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from lab import transfer
from lab.ladder_table import NL
from lab.rung import Answer


def transferred(home: Path) -> str:
    """Set 2, the grid's transfer study (`lab/transfer.py`, PRE-REVIEW, never a verdict), read from
    the results file the study wrote and closed with its `SET` line: the day, code and run that
    made it (`transfer.dated`), its rules, how many scored PASS on some line, and that none goes
    forward. No study written, or one with no stamp: refused, naming the file, never told."""
    path = home / transfer.FOLDER / f"{transfer.NAME}.json"
    again = "`python -m lab.transfer` writes it first"
    if not path.exists():
        sys.exit(f"ladder: no transfer study at {path}; {again}")
    data = json.loads(path.read_text("utf-8"))  # bounded: one study, rewritten whole each run
    if not all(data.get(key) for key in ("made", "code", "run")):
        sys.exit(f"ladder: the transfer study at {path} names no day, code and run; {again}")
    stamp = f"made {data['made']}, code {data['code'][:12]}, run {data['run'][:12]}"
    rows, label = data["rows"], f"{data['label']}, {stamp}"
    rules = dict.fromkeys(row["rule"] for row in rows)
    passed = {row["rule"] for row in rows if row["answer"] == Answer.PASS.name}
    fits = f"{data['fits']} fitted, {data['bare']} bare"
    counts = f"{data['lines']} lines, {len(rows)} scores, {fits}"
    return (
        f"set TRANSFER ({label}): {counts}{NL}SET TRANSFER: {len(rules)} rules, {len(passed)} "
        f"scored PASS on a line, none goes forward ({label}, never a verdict), "
        f"table {path.with_suffix('.md')}"
    )
