"""A worker's work in the auto-tune's tests, on its own: a spawned worker loads the module that
holds its work, and test_lab_tune's loads the cell engine, 1.5 s a worker start for a file
marked done."""

from __future__ import annotations

import os
import time
from collections.abc import Sequence
from pathlib import Path


def mark(folder: Path, cells: Sequence[str]) -> None:
    """Each cell marked done; the cell called fatal ends its worker dead."""
    for name in cells:
        if name == "fatal":
            os._exit(3)
        time.sleep(600 if name == "stuck" else 0)
        (folder / name).write_text("done", encoding="utf-8")
