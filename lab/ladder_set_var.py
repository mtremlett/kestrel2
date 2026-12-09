"""ladder_set_var - SET VAR, named before any result (canon B6): every variant of every ranged
catalogue row entered as a trial in its own register; none is judged yet (GC). A QUARRY row (the
old desk's, marked by `ladder_epon.QUARRY`) is another question's family, never VAR's.
"""

from __future__ import annotations

from pathlib import Path

from lab import ladder, rulebook, trials, variants
from lab.ladder import Plan
from lab.ladder_epon import QUARRY

VAR = Plan("VAR", "set VAR: does a variant of a ranged catalogue row earn on a line?", "VAR")


def entered(home: Path) -> str:
    """Set VAR's family entered before any of it runs: each variant of a ranged row, QUARRY's
    left out, a trial, run or not."""
    book = {n: s for n, s in rulebook.specs().items() if not s.source.startswith(QUARRY)}
    made = variants.family(book)
    register = ladder.begun(home, (), VAR)[0].with_suffix(".trials.jsonl")
    count = trials.enter(register, VAR.question, [variant.spec.name for variant in made])
    return f"SET VAR: {len(made)} variants entered, {count} trials counted; none judged yet (GC)"
