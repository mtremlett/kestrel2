"""store_words - WHAT A STORE BATCH SAYS: the fresh figures, what is still owed, and what this
batch asked, landed and rolled; words only, from figures it is handed."""

from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import date
from typing import Any

from desk.bars_parts import StoreWait
from desk.spans import DAILY, FIVE

SEEN = ("1m", "2m", FIVE, "10m", "15m", "30m", "1h", "4h", "1wk", DAILY)
Key = tuple[str, str]  #: a line's venue and symbol
#: the two ways the store reports a step out of its time: a timed-out read, and its own wait
STORE_CUT = (TimeoutError, StoreWait)


@contextmanager
def named(cut: list[str], name: str) -> Iterator[None]:
    """A store step, read or write, cut at its time in either way is named in `cut`, to be said;
    what was held before stands."""
    try:
        yield
    except STORE_CUT:  # reason: kept by name and said by `unread`
        cut.append(name)


def unread(cut: Sequence[str]) -> str:
    """The store steps cut at their time, as a fault: what they would have told is not known."""
    names = ", ".join(dict.fromkeys(cut))
    return (
        f"; FAULT: store step cut at its time, figures not known or from before it: {names}"
        if cut
        else ""
    )


def say(
    seen: Mapping[Key, Mapping[str, tuple[date, bool]]],
    known: Collection[Key],
    tiers: Sequence[Collection[Key]],
    left: int,
    gaps: Mapping[Key, Mapping[str, date]],
    notes: Mapping[str, Any],
) -> str:
    """The fresh figures in words: ours, the store's, what is left, lines with no bar, holes;
    `holes_cut`: the hole search ran out of its time, so only the holes already known are told."""
    owing = sorted(
        f"{'/'.join(k)} {sp} from {d}" for k, got in gaps.items() for sp, d in got.items()
    )
    holes_owed = f"; HOLES OWED: {f'{len(owing)}: ' + ', '.join(owing) if owing else 'none'}"
    if "holes_cut" in notes:
        found = ", ".join(owing) or "none known, the rest not searched"
        holes_owed = f"; HOLE SEARCH NOT FINISHED, searched again next pass; known holes: {found}"
    never = sorted(f"{v}/{s}" for v, s in known if (v, s) not in seen)
    own = [f for k, got in seen.items() if k in tiers[0] for _, f in got.values()]
    by = {sp: [got[sp][1] for got in seen.values() if sp in got] for sp in SEEN}
    store = ", ".join(f"{sp} {sum(f)} of {len(f)}" for sp, f in by.items())
    ours = f"{sum(own)} of {len(own)} of their spans fresh; whole store, fresh of held: {store}"
    held = f"; NOT WHOLE: {len(never)} known lines hold no bar at all: {', '.join(never)}"
    work = f"; store work left: {left or 'none'}"
    cut = unread(notes["unread"])
    return f"; lines we trade: {ours}{held if never else ''}{holes_owed}{work}{cut}"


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
