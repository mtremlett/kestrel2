"""grid_combo_search - HIS COMBINATION SEARCH IN ONE CALL over the families' settings.

Each family hands its in-or-out answer for every day at each of its settings, one row a
setting. The combinations are listed by `grid_combo.variants` under the phase budget, each is
judged by `grid_combo.earned` on the days from the cut on, and only those whose every part
earns, and which still gain there after every buy and sale pays the single rule's cost
(`grid_search.LEG`), are kept, with how many were tried and how many there were in all.

`python -m lab.grid_combo_search VUSA [family ...]` runs it over a line's sealed daily bars
(`... VUSA 4h [family ...]` over that frame's, its file named with the frame):
each family's setting and stop, of its wave's settings, whose neighbourhood's lowest growth after
costs is highest is picked on the first half alone, then the sets of those settings are judged on
the second half, each day's gain from its open to the next."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from desk import bars as store
from lab import cell, grid_adx_search, grid_combo, history_bars, search_waves, universe
from lab.grid_combo import FEWEST_PARTS, PHASE_CAP, Part, Variant
from lab.grid_search import LEG, WHOLE_RANGES, Priced, daily_gains, day_of, trades_of

AFTER_COSTS = "after costs: every buy and sale charged"  #: a kept file's word


@dataclass(frozen=True)
class Search:
    """The combinations kept, how many were tried, and how many there were without the cap."""

    kept: tuple[Variant, ...]
    tried: int
    total: int


def run(
    blocks: Mapping[str, NDArray[np.bool_]],
    gains: NDArray[np.float64],
    cut: int,
    cap: int = PHASE_CAP,
) -> Search:
    """Every combination of 3-5 families, one setting each, up to `cap`, kept only where its
    every part earns from `cut` on and it
    gains there after costs. A family whose answers are not one row a setting of one
    answer a day of `gains` is refused by name before any is judged."""
    days = len(gains)
    for family, block in blocks.items():
        if block.ndim != 2 or block.shape[1] != days:
            raise ValueError(f"{family}: answers of shape {block.shape}, not (settings, {days})")
    listing = grid_combo.variants({f: len(b) for f, b in blocks.items()}, cap)
    kept = tuple(
        variant
        for variant in listing.chosen
        if len(grid_combo.earned(_parts(variant, blocks), gains, cut)) == len(variant)
        and _pays(_parts(variant, blocks), gains, cut)
    )
    return Search(kept, len(listing.chosen), listing.total)


def _parts(variant: Variant, blocks: Mapping[str, NDArray[np.bool_]]) -> tuple[Part, ...]:
    """The variant's parts, each named for its family and setting."""
    return tuple(Part(f"{f}[{at}]", f, blocks[f][at]) for f, at in variant)


def _pays(parts: tuple[Part, ...], gains: NDArray[np.float64], cut: int) -> bool:
    """Whether the parts held together gain from `cut` on, each buy and each sale paying `LEG`;
    a holding still open at the end has made no sale."""
    held = np.logical_and.reduce([p.held[cut:] for p in parts])
    legs = np.count_nonzero(np.diff(held.astype(np.int8), prepend=0))
    return bool(np.prod(1 + np.where(held, gains[cut:], 0.0)) * (1 - LEG) ** legs > 1)


Pick = tuple[tuple[int, ...], str, int]  #: its setting, its stop, the settings and stops looked at


def _near(family: str, setting: tuple[int, ...]) -> Iterator[tuple[int, ...]]:
    """The setting itself and those one step away along any one of its wave's numbers."""
    for n, values in enumerate(search_waves.GRIDS[family]):
        at = values.index(setting[n])
        for value in values[max(at - 1, 0) : at + 2]:
            yield (*setting[:n], value, *setting[n + 1 :])


def _pick(family: str, early: Sequence[Priced]) -> Pick:
    """The setting and stop, of the family's wave, whose lowest growth after costs among itself
    and its neighbours under that stop is highest; a tie goes to its own growth. One with no
    neighbour that could be called is never picked: nobody can tell it from a lone peak."""
    settings = search_waves.settings(family)
    opens, grew, looked = [bar.open for bar in early], {}, 0
    for setting, stops in zip(settings, cell.family(family, early, settings), strict=True):
        looked += len(stops)
        for stop, decided in stops.items():
            if not isinstance(decided, str):
                gains = daily_gains(trades_of(decided, opens), early)
                grew[setting, stop.value] = float(np.prod(1 + gains))
    scored = []
    for (s, stopped), own in grew.items():
        beside = [grew[n, stopped] for n in _near(family, s) if n != s and (n, stopped) in grew]
        if beside:
            scored.append((min(own, *beside), own, s, stopped))
    if not scored:
        raise ValueError(f"{family}: no setting and neighbour could be called on the early years")
    _, _, best, stopped = max(scored)
    return best, stopped, looked


def _held(family: str, pick: Pick, bars: Sequence[Priced]) -> NDArray[np.bool_]:
    """Each day the picked setting holds from its open to the next open, over every bar."""
    (stops,) = cell.family(family, bars, [pick[0]])
    decided = next(d for s, d in stops.items() if s.value == pick[1])
    if isinstance(decided, str):
        raise ValueError(f"{family} {pick}: not called on the whole line: {decided}")
    held = np.zeros(len(bars) - 1, dtype=np.bool_)
    for bought, sold, _, _ in trades_of(decided, [bar.open for bar in bars]):
        held[bought : sold if sold is not None else len(held)] = True
    return held


def _day(bars: Sequence[Priced], at: int) -> str:
    """The day of bar `at`, as text."""
    return day_of(bars[at]).isoformat()


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_combo_search VUSA [frame] [family ...]`: every family when none is named,
    the days when no frame is."""
    symbol, *families = argv
    frame = [families.pop(0)] if families and families[0] in history_bars.READS else []
    families = families or sorted(WHOLE_RANGES)
    if len(families) < FEWEST_PARTS:
        raise ValueError(f"{len(families)} families: a combination needs {FEWEST_PARTS}")
    home = Path(env["KESTREL2_DATA"])
    listed = (*universe.UNIVERSE, *universe.WATCHLIST)
    named = [each for each in listed if each.symbol == symbol]
    if not named:
        raise ValueError(f"{symbol}: not on the research list or among his held lines")
    line = named[0]
    bars = grid_adx_search.frame_bars(home, line, *(frame or [store.DAILY]))
    cut = len(bars) // 2
    picks = {f: _pick(f, bars[:cut]) for f in families}
    opens = np.array([float(bar.open) for bar in bars])
    blocks = {f: _held(f, p, bars)[None, :] for f, p in picks.items()}
    found = run(blocks, opens[1:] / opens[:-1] - 1, cut)
    name = "-".join(("combinations", line.venue, symbol, *frame))
    file = home / "grid_search" / f"{name}.json"
    file.parent.mkdir(exist_ok=True)
    kept = [[f for f, _ in variant] for variant in found.kept]
    written = {
        "settings": {f: {"setting": list(s), "stop": stop} for f, (s, stop, _) in picks.items()},
        "picked_from": sum(p[2] for p in picks.values()),
        "first": _day(bars, 0),
        "cut": _day(bars, cut),
        "last": _day(bars, -1),
        "kept": kept,
        "tried": found.tried,
        "total": found.total,
        "holding_later": float(opens[-1] / opens[cut] - 1),
        "gains": AFTER_COSTS,
    }
    file.write_text(json.dumps(written, indent=1), encoding="utf-8")
    sys.stdout.write(
        f"{found.tried} combinations tried of {found.total}, {len(kept)} kept, parts picked from"
        f" {written['picked_from']} settings and stops, kept only"
        f" if they gain after costs; holding the line over the same later days gained"
        f" {written['holding_later']:+.1%} before costs, in {file}\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
