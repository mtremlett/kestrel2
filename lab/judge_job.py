"""judge_job - THE LADDER JOB'S ONE PASS: THE DOOR FIRST, THEN THE BOARD JUDGES THE REAL BOOK."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

from lab import history_bars, rulebook
from lab import judge_board as jb
from lab.judge_kept import Store


def run(data: Path, judged: date, door: Callable[[], None]) -> tuple[str, ...]:
    """Ask the door's check; when it raises nothing is judged or kept. When it opens, the board's
    own command judges the real book first on the store's prices under `data`, keeping each cell
    and answer there; then each rule of the research catalogue is asked by name into the same
    place. A rule the board refuses is one line naming it and why; any other fault stays loud."""
    door()
    bars, store = history_bars.reader(data), Store(data / "judge_kept")
    rows = jb.command(bars, judged, store=store, keep=data)
    for name in sorted(rulebook.specs()):
        try:
            rows += jb.command(bars, judged, store=store, keep=data, only=name)
        except jb.Refused as why:
            rows += (f"{name}: refused, {why}",)
    return rows
