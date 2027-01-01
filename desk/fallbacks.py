"""fallbacks - WHY A DAILY BAR IS NOT THE BROKER'S (RB-1181, O901): a day a lower source filled,
kept beside the database with each higher source's own words for not giving it. A fallback that
kept no reason hid for a fortnight that the broker was never asked for most lines."""

from __future__ import annotations

import functools
import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

from desk.bars import Source
from desk.lines import Line


def _at(path: Path) -> Path:
    return path.with_suffix(".fallbacks.jsonl")


@functools.cache
def _seen(file: Path) -> set[str]:
    """The rows a file holds, read once a process: the same fallback is kept once."""
    if not file.exists():
        return set()
    with file.open(encoding="utf-8") as rows:
        return {row.rstrip("\n") for row in rows}


def keep(path: Path, line: Line, day: date, source: Source, why: Sequence[str]) -> None:
    """One day of a line that source filled, beside the database at path, with why the higher
    sources did not; a row already kept is not kept again."""
    row = {"symbol": line.symbol, "venue": line.venue, "day": str(day), "source": source.value}
    text = json.dumps({**row, "why": list(why)})
    if text in _seen(_at(path)):
        return
    _at(path).parent.mkdir(parents=True, exist_ok=True)
    with _at(path).open("a", encoding="utf-8") as kept:
        kept.write(text + "\n")
    _seen(_at(path)).add(text)


def read(path: Path) -> list[dict[str, Any]]:
    """The fallbacks kept beside the database at path, oldest first."""
    if not _at(path).exists():
        return []
    with _at(path).open(encoding="utf-8") as rows:
        return [json.loads(row) for row in rows]
