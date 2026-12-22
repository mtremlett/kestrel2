"""card_freeze - A BATCH OF CARD ROWS FIXED BEFORE ANY RESULT IS SEEN.

`lab/cards_frozen.toml` holds a mark for each row of the batch: a digest of the row's file and of
the engine that reads it. A row carries its card's own digest, so a change to any of the three
since the freeze is seen. A row that may not be judged is refused with the reason."""

from __future__ import annotations

import hashlib
import tomllib
from pathlib import Path

from lab import card_dates, card_rows, search_sums
from lab.card_rows import CARDS

FROZEN_ROWS = Path(__file__).with_name("cards_frozen.toml")  #: its `[rows]`: card id = `mark`
#: what turns a row into holdings, the calendar aside
ENGINE = tuple(Path(str(m.__file__)) for m in (card_rows, card_dates, search_sums))


def digest(*paths: Path) -> str:
    """The files' digest, their line ends alike on every machine."""
    texts = (path.read_text(encoding="utf-8") for path in paths)  # bounded: a row, a card or code
    return hashlib.sha256("\0".join(texts).encode()).hexdigest()


def mark(name: str) -> str:
    """What a row is frozen under."""
    return digest(CARDS / f"{name}.toml", *ENGINE)


def refusal(name: str, notes: Path) -> str | None:
    """Why a row may not be judged, or None; `notes` is the folder the cards themselves are in."""
    row = CARDS / f"{name}.toml"
    if not row.exists():
        return f"{name} has no row in {CARDS.name}"
    frozen = tomllib.loads(FROZEN_ROWS.read_text(encoding="utf-8"))["rows"]  # bounded: one batch
    if name not in frozen:
        return f"{name} is not frozen in {FROZEN_ROWS.name}"
    if frozen[name] != mark(name):
        return f"{name}: its row or the engine changed since it was frozen"
    raw = tomllib.loads(row.read_text(encoding="utf-8"))  # bounded: one row
    card = notes / raw["card"]
    if not card.exists() or digest(card) != raw["card_sha256"]:
        return f"{name}: its card is gone or changed since the row was written from it"
    return None
