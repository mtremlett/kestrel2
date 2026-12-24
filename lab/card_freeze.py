"""card_freeze - A BATCH OF CARD ROWS FIXED BEFORE ANY RESULT IS SEEN.

`lab/cards_frozen.toml` holds a mark for each row of the batch: a digest of the row's file and of
the engine that reads it, its blocks and the road to the board with it. A row carries its card's own
digest, so a change to any of the three since the freeze is seen. Its `[confirmed]` holds each card
a second reader found FAITHFUL to its author, by the digest of the card as read: no other card's
row may be judged. A row that may not be judged is refused with the reason."""

from __future__ import annotations

import ast
import hashlib
import tomllib
from pathlib import Path

from lab.card_anchors import DATE_LISTS
from lab.card_rows import CARDS

LAB = Path(__file__).parent

FROZEN_ROWS = Path(__file__).with_name("cards_frozen.toml")  #: its `[rows]`: card id = `mark`
NO_SUMS = {"lines", "store", "store_parts", "venues"}  #: the desk's lists, bars and calendar


def _with_sums(files: tuple[Path, ...]) -> tuple[Path, ...]:
    """These files, then the desk's own modules they take their arithmetic from, and theirs."""
    found, todo = dict.fromkeys(files), list(files)
    while todo:
        tree = ast.parse(todo.pop().read_text(encoding="utf-8"))  # bounded: one source file
        for node in (n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)):
            home, _, module = str(node.module).partition(".")
            named = {module} if module else {alias.name for alias in node.names}
            for name in sorted(named - NO_SUMS) if home == "desk" else ():
                if (path := LAB.parent / "desk" / f"{name}.py") not in found:
                    found[path] = None
                    todo.append(path)
    return tuple(found)


#: what turns a row into holdings, the calendar and the ladder's own files aside
ENGINE = _with_sums(
    (
        *(LAB / f"card_{part}.py" for part in ("rows", "dates", "anchors", "pairs", "board")),
        LAB / "search_sums.py",
        LAB / "spec.py",
        *sorted(LAB.glob("block*.py")),
    )
)


def digest(*paths: Path) -> str:
    """The files' digest, their line ends alike on every machine."""
    texts = (path.read_text(encoding="utf-8") for path in paths)  # bounded: a row, a card or code
    return hashlib.sha256("\0".join(texts).encode()).hexdigest()


def mark(name: str) -> str:
    """What a row is frozen under: itself, the engine and the lists of dates it may read."""
    return digest(CARDS / f"{name}.toml", *ENGINE, *sorted(DATE_LISTS.glob("*.toml")))


def unconfirmed(name: str) -> str | None:
    """What is missing before a second reader has confirmed the row's card, or None."""
    row = CARDS / f"{name}.toml"
    if not row.exists():
        return f"{name} has no row in {CARDS.name}"
    kept = tomllib.loads(FROZEN_ROWS.read_text(encoding="utf-8"))["confirmed"]  # bounded: one batch
    if name not in kept:
        return "no second reader has found its card faithful"
    raw = tomllib.loads(row.read_text(encoding="utf-8"))  # bounded: one row
    if raw.get("card_sha256") != kept[name]:
        return "its card is not the one the second reader read: it changed since, or the row did"
    return None


def refusal(name: str, notes: Path | None = None) -> str | None:
    """Why a row may not be judged, or None; with `notes`, the folder the cards themselves are in,
    its card is held to the row as well."""
    if why := unconfirmed(name):
        return why
    row = CARDS / f"{name}.toml"
    frozen = tomllib.loads(FROZEN_ROWS.read_text(encoding="utf-8"))["rows"]  # bounded: one batch
    if name not in frozen:
        return f"{name} is not frozen in {FROZEN_ROWS.name}"
    if frozen[name] != mark(name):
        return f"{name}: its row or the engine changed since it was frozen"
    if notes is None:
        return None
    raw = tomllib.loads(row.read_text(encoding="utf-8"))  # bounded: one row
    card = notes / raw["card"]
    if not card.exists() or digest(card) != raw["card_sha256"]:
        return f"{name}: its card is gone or changed since the row was written from it"
    return None
