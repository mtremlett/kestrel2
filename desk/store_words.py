"""store_words - WHAT A STORE BATCH SAYS: the fresh figures, what is still owed, and what this
batch asked, landed and rolled; words only, from figures it is handed."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from datetime import date
from typing import Any

from desk.spans import DAILY, FIVE

SEEN = ("1m", "2m", FIVE, "10m", "15m", "30m", "1h", "4h", "1wk", DAILY)
Key = tuple[str, str]  #: a line's venue and symbol


def say(
    seen: Mapping[Key, Mapping[str, tuple[date, bool]]],
    known: Collection[Key],
    tiers: Sequence[Collection[Key]],
    left: int,
    gaps: Mapping[Key, Mapping[str, date]],
    cut: bool,
) -> str:
    """The fresh figures in words: ours, the store's, what is left, lines with no bar, holes;
    `cut`: the hole search ran out of its time, so only the holes already known are told."""
    owing = sorted(
        f"{'/'.join(k)} {sp} from {d}" for k, got in gaps.items() for sp, d in got.items()
    )
    holes_owed = f"; HOLES OWED: {f'{len(owing)}: ' + ', '.join(owing) if owing else 'none'}"
    if cut:
        found = ", ".join(owing) or "none known, the rest not searched"
        holes_owed = f"; HOLE SEARCH NOT FINISHED, searched again next pass; known holes: {found}"
    never = sorted(f"{v}/{s}" for v, s in known if (v, s) not in seen)
    own = [f for k, got in seen.items() if k in tiers[0] for _, f in got.values()]
    by = {sp: [got[sp][1] for got in seen.values() if sp in got] for sp in SEEN}
    store = ", ".join(f"{sp} {sum(f)} of {len(f)}" for sp, f in by.items())
    ours = f"{sum(own)} of {len(own)} of their spans fresh; whole store, fresh of held: {store}"
    held = f"; NOT WHOLE: {len(never)} known lines hold no bar at all: {', '.join(never)}"
    work = f"; store work left: {left or 'none'}"
    return f"; lines we trade: {ours}{held if never else ''}{holes_owed}{work}"


def _pace(row: Mapping[str, Any]) -> str:
    """The broker's speed in words; nothing where the batch holds none."""
    return f", {row['pages_a_minute']} pages a minute" if "pages_a_minute" in row else ""


def batch(row: Mapping[str, Any], small: str | None, ended: bool) -> str:
    """This batch's own counts, and why it ended early if it did."""
    return (
        f"; this batch ({small or 'full size'}): {row['pages']} pages asked, "
        f"{row['with_bars']} with bars, {row['empty']} empty, {row['refused']} refused, "
        f"{row['bars']} bars landed, {row['archived']} from the archive, "
        f"{row['unvouched']} unvouched, {row['rolled']} rolled{_pace(row)}"
        f"{'; ENDED: ' * ended}{row['ended']}"
    )
