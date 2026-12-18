"""snapshot - the nightly backup copy (R-RUNNER-13, DAT-11): one consistent copy of each price
database and of every record the desk keeps in its folder (the ledger, records, stops, switch,
halts, checks, order times: each `desk/*.csv`, never a rehearsal's folder), written into the
`backup` folder of the data folder, for his own backup of the PC to pick up. A database is
copied by SQLite's own backup, so a copy taken while a keeper writes is whole; a record is a
file swapped in whole, so a plain copy is whole too. A snapshot is built in a folder of its own
and named only when complete, so a stopped run leaves no half snapshot among the kept ones. The
last few are kept. Nothing is ever written elsewhere."""

from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

BACKUP, KEEP = "backup", 2  #: the folder inside the data folder; how many snapshots stay
DATABASES = ("market_history.db", "market_live.db", "market.db", "bars.db")  #: those present
DAILY = "daily"  #: the daily store's folder, copied whole when present
RECORDS = "desk"  #: the desk's folder, whose top-level csv records are copied
STAMP = "%Y%m%dT%H%M%SZ"


def _copy_database(source: Path, target: Path) -> None:
    with (
        closing(sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)) as read,
        closing(sqlite3.connect(target)) as write,
    ):
        read.backup(write)
        verdict = write.execute("PRAGMA integrity_check").fetchone()[0]
    if verdict != "ok":
        raise RuntimeError(f"snapshot of {source} fails SQLite's integrity check: {verdict}")


def snapshot(data: Path, now: datetime, keep: int = KEEP) -> Path:
    """Write one snapshot of everything held under `data`; keep the newest `keep`."""
    held = [data / name for name in DATABASES if (data / name).is_file()]
    if not held:
        raise FileNotFoundError(f"no price database under {data}: nothing to snapshot")
    folder = data / BACKUP
    folder.mkdir(exist_ok=True)
    final = folder / now.astimezone(UTC).strftime(STAMP)
    if final.exists():
        raise FileExistsError(f"a snapshot named {final.name} is already kept in {folder}")
    building = folder / f"{final.name}.partial"
    shutil.rmtree(building, ignore_errors=True)  # the leftover of a run that was stopped
    building.mkdir()
    for path in held:
        _copy_database(path, building / path.name)
    for record in sorted((data / RECORDS).glob("*.csv")):
        shutil.copy2(record, building / record.name)
    if (data / DAILY).is_dir():
        shutil.copytree(data / DAILY, building / DAILY)
    building.rename(final)
    kept = sorted(p for p in folder.iterdir() if p.is_dir() and p.suffix != ".partial")
    partial = (p for p in folder.iterdir() if p.is_dir() and p.suffix == ".partial")
    for old in [*kept[:-keep], *(p for p in partial if p.name < kept[-1].name)]:
        shutil.rmtree(old)
    return final


def _counts(path: Path) -> dict[str, int]:
    """Each table's name (1), and the bars of each (venue, symbol, span) of the bar table."""
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
        found = {r[0]: 1 for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "bar" in found:
            rows = db.execute("SELECT venue, symbol, span, count(*) FROM bar GROUP BY 1, 2, 3")
            found.update({f"bar {v} {s} {p}": n for v, s, p, n in rows})
    return found


def restored_whole(data: Path, copy: Path) -> list[str]:
    """Restore `copy` into a scratch folder, open each database in it and count it against the
    live one; name every copy that fails to open or differs. The scratch folder is removed."""
    named: list[str] = []
    with tempfile.TemporaryDirectory(prefix="restore-") as scratch:
        restored = Path(scratch) / copy.name
        shutil.copytree(copy, restored)
        for path in sorted(restored / d.name for d in data.glob("*.db")):
            try:
                theirs, ours = _counts(path), _counts(data / path.name)
            except sqlite3.Error as error:
                named.append(f"{path.name} will not open or count: {error}")
                continue
            named += [
                f"{path.name} {key}: {theirs.get(key, 0)} restored, {ours.get(key, 0)} live"
                for key in sorted(theirs.keys() | ours.keys())
                if theirs.get(key) != ours.get(key)
            ]
    return named


if __name__ == "__main__":
    try:
        data_folder = Path(os.environ["KESTREL2_DATA"])
        made = snapshot(data_folder, datetime.now(UTC))
        faults = restored_whole(data_folder, made)
        if faults:
            sys.exit("snapshot restored but differs: " + "; ".join(faults))
    except (KeyError, OSError, RuntimeError, sqlite3.Error) as error:
        sys.exit(f"snapshot failed: {error!r}")
    sys.stdout.write(f"snapshot: {made}\n")
