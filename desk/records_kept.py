"""backup - the fill ledger and the day records copied twice, and a restore drilled every 28 days
(DQ-05, DQ-09). Every csv the desk keeps (ledger, records, stops...) and his fall release, cause
and signature are copied whole into a stamped folder in two places, each with the hash of every
file; his own backup of PYTHON carries both off the PC (the first beside the data folder's
`backup`, the second a sibling of the data folder). A copy is built under a name of its own and
named only when complete. The drill restores the newest copy into a scratch folder, checks every
hash, opens the book from it (`answer`: holdings, cash, stops, halts; a record the book needs and
the copy lacks is named), and is logged; it falls due after 28 days. The desk never writes to
E:."""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book_fills, halt
from desk.book_parts2 import LEDGER, STOPS, fills, levels
from desk.day_parts import FALL_CAUSE, FALL_RELEASE, FALL_SIGNED
from desk.halt import BLOCKED

SUMS, DRILLS, KEEP, DRILL_EVERY = "SHA256SUMS", "drills.log", 30, timedelta(days=28)
STAMP = "%Y%m%dT%H%M%SZ"
FIRST, SECOND = "backup_records", "kestrel2_backup"  #: folder names: in the data folder, beside it


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copy(source: Path, home: Path, stamp: str) -> Path:
    final, building = home / stamp, home / f"{stamp}.partial"
    if final.exists():
        raise FileExistsError(f"a backup named {stamp} is already kept in {home}")
    if building.exists():  #: the leftover of a run that was stopped; one that stays is raised
        shutil.rmtree(building)
    building.mkdir(parents=True)
    found = sorted([*source.glob("*.csv"), *(source / BLOCKED).glob("*.csv")])
    his = (FALL_RELEASE, FALL_CAUSE, FALL_SIGNED)  #: what he wrote of a fall, where he has
    found += [source / n for n in his if (source / n).is_file()]
    names = [p.relative_to(source).as_posix() for p in found]  #: the mornings' lists beside
    for name in names:
        (building / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, building / name)
    (building / SUMS).write_text("".join(f"{_hash(building / n)}  {n}\n" for n in names), "utf-8")
    building.rename(final)
    for old in sorted(p for p in home.iterdir() if p.is_dir() and p.suffix != ".partial")[:-KEEP]:
        shutil.rmtree(old)
    return final


def verify(copy: Path) -> int:
    """Check every file of a copy against its recorded hash; return how many files it holds."""
    lines = (copy / SUMS).read_text("utf-8").splitlines()
    for line in lines:
        digest, _, name = line.partition("  ")
        if not (copy / name).is_file() or _hash(copy / name) != digest:
            raise RuntimeError(f"backup {copy}: {name} is missing or differs from its hash")
    return len(lines)


def answer(root: Path) -> tuple[dict[str, int], Decimal, dict[str, Decimal], tuple[halt.Halt, ...]]:
    """What the book says of a records folder: holdings, cash (sales less buys), the stops rested
    and the halts called. The records the book cannot do without are named when missing."""
    lacking = [n for n in (LEDGER, STOPS) if not (root / n).is_file()]
    if lacking:
        raise FileNotFoundError(
            f"the book cannot be opened from {root}: {', '.join(lacking)} missing"
        )
    cash = -sum((f.price * f.quantity for f in fills(root)), Decimal(0))
    return book_fills.positions(root), cash, levels(root), halt.kept(root)


def back_up(root: Path, now: datetime, data: Path) -> tuple[Path, Path]:
    """Copy the csv files under `root` twice; both copies are verified before this returns."""
    if not any(root.glob("*.csv")):
        raise FileNotFoundError(f"no csv under {root}: nothing to back up")
    stamp = now.astimezone(UTC).strftime(STAMP)
    copies = (_copy(root, data / FIRST, stamp), _copy(root, data.parent / SECOND, stamp))
    for copy in copies:
        verify(copy)
    return copies


def drill_due(data: Path, now: datetime) -> bool:
    """True when no restore drill is logged, or the last was 28 or more days ago."""
    log = data / FIRST / DRILLS
    if not log.is_file():
        return True
    words = log.read_text("utf-8").split()
    try:
        last = datetime.strptime(words[-1], STAMP).replace(tzinfo=UTC)
    except (IndexError, ValueError) as error:
        raise ValueError(f"{log} ends with no drill moment in the form {STAMP}") from error
    return now - last >= DRILL_EVERY


def drill(data: Path, now: datetime, scratch: Path) -> int:
    """Restore the second copy's newest backup into `scratch`, verify it, and log it."""
    home = data.parent / SECOND
    kept = [p for p in home.iterdir() if p.is_dir() and not p.suffix] if home.is_dir() else []
    if not kept:
        raise FileNotFoundError(f"no backup to drill in {home}")
    newest = max(kept)
    restored = scratch / newest.name
    shutil.copytree(newest, restored)
    count = verify(restored)
    answer(restored)
    with (data / FIRST / DRILLS).open("a", encoding="utf-8") as log:
        log.write(f"{count} files restored from {newest.name} at {now.astimezone(UTC):{STAMP}}\n")
    return count


if __name__ == "__main__":
    import tempfile

    kept, moment = Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC)
    try:
        made = back_up(kept / "desk", moment, kept)
        with tempfile.TemporaryDirectory() as scratch:
            drilled = drill(kept, moment, Path(scratch)) if drill_due(kept, moment) else None
    except (KeyError, OSError, RuntimeError) as error:
        sys.exit(f"backup failed: {error!r}")
    sys.stdout.write(f"backup: {made[0]} and {made[1]}; restore drill: {drilled or 'not due'}\n")
