"""Rolling old research files off the drive (OPS-07, his 23 Nov ruling): duplicates deleted, the
rest listed, never deleted unasked."""

from __future__ import annotations

import csv
import filecmp
import json
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import backfill, keeper
from desk.lines import Line
from desk.store import Bar


def rolloff(old: Path, kept: Path) -> tuple[list[Path], list[Path]]:
    """Roll old research files off the drive (OPS-07, his 23 Nov ruling): a file whose copy of
    the same relative name under `kept` matches it byte for byte is a true duplicate and is
    deleted; every other file is only returned, to be listed for his yes. -> (deleted, listed)."""
    deleted, listed = [], []
    for file in sorted(f for f in old.rglob("*") if f.is_file()):
        twin = kept / file.relative_to(old)
        if twin.is_file() and filecmp.cmp(file, twin, shallow=False):
            file.unlink()
            deleted.append(file)
        else:
            listed.append(file)
    return deleted, listed


def _held_rows(file: Path, home: Path, lines: Iterable[Line]) -> bool:
    """True when the file is a CSV of daily bars (symbol, day, open, high, low, close, volume)
    and the store holds every row exactly; unreadable, unknown or differing, False."""
    by_name, held = {line.symbol: line for line in lines}, {}
    try:
        with file.open(newline="", encoding="utf-8") as rows:
            for row in csv.DictReader(rows):
                line = by_name[row["symbol"]]
                if line.symbol not in held:
                    held[line.symbol] = {b.day: b for b in backfill._held(home / keeper.HOT, line)}
                at = held[line.symbol].get(date.fromisoformat(row["day"]))
                o, h, lo, c = (Decimal(row[k]) for k in ("open", "high", "low", "close"))
                if at is None or at != Bar(at.day, o, h, lo, c, int(row["volume"])):
                    return False
    except (
        KeyError,
        ValueError,
        ArithmeticError,
        OSError,
    ):  # an unknown line, a bad row or file: kept, named
        return False
    return True


def rolloff_rows(
    files: Iterable[Path], home: Path, lines: Iterable[Line]
) -> tuple[list[Path], list[Path]]:
    """Old research files with no byte twin, checked row by row against the store: a file whose
    every row the store holds is safe to roll; any other is kept. Nothing is deleted.
    -> (safe, kept)."""
    safe: list[Path] = []
    kept: list[Path] = []
    every = tuple(lines)
    for file in files:
        (safe if _held_rows(file, home, every) else kept).append(file)
    return safe, kept


def write_rolloff_rows(folder: Path, home: Path, lines: Iterable[Line]) -> Path:
    """Every file under the folder judged by `rolloff_rows`; the lists are written to
    `rolloff_rows.json` in the data home, where the runner job reads them. Nothing is deleted."""
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    safe, kept = rolloff_rows(files, home, lines)
    path = home / "rolloff_rows.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps({"safe": [str(p) for p in safe], "kept": [str(p) for p in kept]}), "utf-8"
    )
    temp.replace(path)
    return path
