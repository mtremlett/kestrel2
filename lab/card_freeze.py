"""card_freeze - A BATCH OF CARD ROWS FIXED BEFORE ANY RESULT IS SEEN.

`lab/cards_frozen.toml` holds a mark for each row of the batch: a digest of the row's file and of
the engine that reads it, its blocks and the road to the board with it. A row carries its card's own
digest, so a change to any of the three since the freeze is seen. Its `[confirmed]` holds each card
a second reader found FAITHFUL to its author, by the digest of the card as read: no other card's
row may be judged. A row that may not be judged is refused with the reason."""

from __future__ import annotations

import hashlib
import tomllib
from pathlib import Path

from desk import eponymous_breakouts, eponymous_clenow_momentum, strategy, strategy_parts
from lab import card_dates, card_rows, search_sums
from lab.card_rows import CARDS

LAB = Path(__file__).parent

FROZEN_ROWS = Path(__file__).with_name("cards_frozen.toml")  #: its `[rows]`: card id = `mark`
RULES = (card_rows, card_dates, search_sums, strategy, strategy_parts)
HELPERS = (eponymous_breakouts, eponymous_clenow_momentum)  #: whose sums the blocks read
#: what turns a row into holdings, the calendar and the ladder's own files aside
ENGINE = (
    *(Path(str(m.__file__)) for m in (*RULES, *HELPERS)),
    LAB / "card_board.py",
    LAB / "spec.py",
    *sorted(LAB.glob("block*.py")),
)


def digest(*paths: Path) -> str:
    """The files' digest, their line ends alike on every machine."""
    texts = (path.read_text(encoding="utf-8") for path in paths)  # bounded: a row, a card or code
    return hashlib.sha256("\0".join(texts).encode()).hexdigest()


def mark(name: str) -> str:
    """What a row is frozen under."""
    return digest(CARDS / f"{name}.toml", *ENGINE)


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
