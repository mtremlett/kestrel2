"""feasibility_fills - the fills' kept cost as the A-GATE's fourth demand reads it (G2 (4)).

It counts only when the fills reach into the sixty sessions it is compared over (RB-1176).
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path


def fill_cost(path: Path, first: date | None) -> tuple[str, list[str]]:
    """What the record at `path` says, and what is wanting of it; `first` is the first of the
    sixty sessions, None before there is one to compare the fills' last day with."""
    text = path.read_text(encoding="utf-8") if path.exists() else None  # bounded: one record
    cost = {} if text is None else json.loads(text)
    verdict = None if text is None else cost["verdict"]
    said = f", fill cost {verdict or 'has no verdict'}"
    wants = [] if verdict == "within" else ["a measured cost within 1.25 times the model's"]
    through = None if cost.get("through") is None else date.fromisoformat(cost["through"])
    if through is not None:
        said += f" on fills to {through}"
    if text is not None and first is not None and (through is None or through < first):
        wants.append("a cost measured inside the sixty sessions")
    return said, wants
