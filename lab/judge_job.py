"""judge_job - THE LADDER JOB'S ONE PASS: THE DOOR FIRST, THEN THE BOARD JUDGES THE REAL BOOK."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

from lab import history_bars
from lab import judge_board as jb
from lab.judge_kept import Store


def run(data: Path, judged: date, door: Callable[[], None]) -> tuple[str, ...]:
    """Ask the door's check; when it raises nothing is judged or kept. When it opens, the board's
    own command judges every strategy of the real book on the store's prices under `data`, keeping
    each cell and answer there, and its rows are returned."""
    door()
    return jb.command(
        history_bars.reader(data), judged, store=Store(data / "judge_kept"), keep=data
    )
