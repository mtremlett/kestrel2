"""snapshot - the nightly backup copy (R-RUNNER-13, DAT-11): one consistent copy of each price
database and of every record the desk keeps in its folder (the ledger, records, stops, switch,
halts, checks, order times: each `desk/*.csv`, never a rehearsal's folder), written into the
`backup` folder of the data folder, for his own backup of the PC to pick up. A database is
copied by SQLite's own backup, so a copy taken while a keeper writes is whole; a record is a
file swapped in whole, so a plain copy is whole too. A snapshot is built in a folder of its own
and named only when complete, so a stopped run leaves no half snapshot among the kept ones. The
last few are kept. Nothing is ever written elsewhere."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from desk.day_parts import FALL_CAUSE, FALL_RELEASE, FALL_SIGNED
from desk.drills import keep as keep_drill
from desk.messenger import MESSAGES

BACKUP, KEEP = "backup", 2  #: the folder inside the data folder; how many snapshots stay
FALL_WORDS = (FALL_CAUSE, FALL_RELEASE, FALL_SIGNED)  #: his three words of a big fall, kept whole
DATABASES = ("market_history.db", "market_live.db", "market.db", "bars.db")  #: those present
DAILY = "daily"  #: the daily store's folder, copied whole when present
RECORDS = "desk"  #: the desk's folder, whose top-level csv records are copied
CONFORMANCE = "conformance"  #: the order tests' folder: its csv files are copied
TALLY = "tally.json"  #: what each database held when copied, beside its copy
STAMP = "%Y%m%dT%H%M%SZ"


def _counts(db: sqlite3.Connection) -> dict[str, int]:
    """Each table's name (1), and the bars of each (venue, symbol, span) of the bar table."""
    found = {r[0]: 1 for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "bar" in found:
        rows = db.execute("SELECT venue, symbol, span, count(*) FROM bar GROUP BY 1, 2, 3")
        found.update({f"bar {v} {s} {p}": n for v, s, p, n in rows})
    return found


def _copy_database(source: Path, target: Path) -> dict[str, int]:
    """Copy `source`; return what it held at the moment copied (one read transaction)."""
    with (
        closing(sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)) as read,
        closing(sqlite3.connect(target)) as write,
    ):
        read.execute("BEGIN")
        held = _counts(read)
        read.backup(write)
        verdict = write.execute("PRAGMA integrity_check").fetchone()[0]
    if verdict != "ok":
        raise RuntimeError(f"snapshot of {source} fails SQLite's integrity check: {verdict}")
    return held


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
    held += [p for p in [data / RECORDS / MESSAGES] if p.is_file()]
    counted = {path.name: _copy_database(path, building / path.name) for path in held}
    book = data / CONFORMANCE
    if book.is_dir():
        (building / CONFORMANCE).mkdir()
        for sheet in sorted(book.glob("*.csv")):
            shutil.copy2(sheet, building / CONFORMANCE / sheet.name)
    (building / TALLY).write_text(json.dumps(counted), encoding="utf-8")
    for record in sorted((data / RECORDS).glob("*.csv")):
        shutil.copy2(record, building / record.name)
    for word in FALL_WORDS:
        if (data / RECORDS / word).is_file():
            shutil.copy2(data / RECORDS / word, building / word)
    if (data / DAILY).is_dir():
        shutil.copytree(data / DAILY, building / DAILY)
    building.rename(final)
    kept = sorted(p for p in folder.iterdir() if p.is_dir() and p.suffix != ".partial")
    partial = (p for p in folder.iterdir() if p.is_dir() and p.suffix == ".partial")
    for old in [*kept[:-keep], *(p for p in partial if p.name < kept[-1].name)]:
        shutil.rmtree(old)
    return final


def restored_whole(copy: Path) -> list[str]:
    """Restore `copy` into a scratch folder, open each database in it and count it against what
    the live one held when copied; name every one that fails to open or differs. The scratch
    folder is removed."""
    named: list[str] = []
    held = json.loads((copy / TALLY).read_text(encoding="utf-8"))  # bounded: a count a line
    with tempfile.TemporaryDirectory(prefix="restore-") as scratch:
        restored = Path(scratch) / copy.name
        shutil.copytree(copy, restored)
        for name, ours in sorted(held.items()):
            try:
                with closing(
                    sqlite3.connect(f"{(restored / name).as_uri()}?mode=ro", uri=True)
                ) as db:
                    theirs = _counts(db)
            except sqlite3.Error as error:
                named.append(f"{name} will not open or count: {error}")
                continue
            named += [
                f"{name} {key}: {theirs.get(key, 0)} restored, {ours.get(key, 0)} held when copied"
                for key in sorted(theirs.keys() | ours.keys())
                if theirs.get(key) != ours.get(key)
            ]
    return named


def restore_drill(copy: Path, root: Path, at: datetime) -> list[str]:
    """The restore drill (G2 (5)): `copy` restored and counted; only a whole one is dated on the
    record in `root`, under at's day. The faults of a broken one are returned."""
    faults = restored_whole(copy)
    if not faults:
        keep_drill(root, at, "restore a backup")
    return faults


if __name__ == "__main__":
    try:
        data_folder = Path(os.environ["KESTREL2_DATA"])
        started = datetime.now(UTC)
        made = snapshot(data_folder, started)
        faults = restore_drill(made, data_folder / RECORDS, started)
        if faults:
            sys.exit("snapshot restored but differs: " + "; ".join(faults))
    except (KeyError, OSError, RuntimeError, sqlite3.Error) as error:
        sys.exit(f"snapshot failed: {error!r}")
    sys.stdout.write(f"snapshot: {made}\n")
