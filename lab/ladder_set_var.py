"""ladder_set_var - SET VAR, named before any result (canon B6): every variant of every ranged
catalogue row entered as a trial in its own register; none is judged yet (GC).
"""

from __future__ import annotations

from pathlib import Path

from lab import ladder, rulebook, trials, variants
from lab.ladder import Plan

VAR = Plan("VAR", "set VAR: does a variant of a ranged catalogue row earn on a line?", "VAR")


def entered(home: Path) -> str:
    """Set VAR's family entered before any of it runs: each variant a trial, run or not."""
    made = variants.family(rulebook.specs())
    register = ladder.begun(home, (), VAR)[0].with_suffix(".trials.jsonl")
    count = trials.enter(register, VAR.question, [variant.spec.name for variant in made])
    return f"SET VAR: {len(made)} variants entered, {count} trials counted; none judged yet (GC)"
