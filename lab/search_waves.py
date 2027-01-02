"""search_waves - THE SEARCH IN WAVES, AN INDICATOR AT A TIME, PRICE AGAINST THE EMA FIRST (RB-1114)
A wave is one family of `search_waves.toml`: every line gets its whole neighbourhood of settings.
The waves of the Connors families, the two-length stochastic RSI and the Bollinger reversion over
its EMA follow them, each declared beside its rule.
Here, the waves in their order and each one's settings, and what a wave found:
`python -m lab.search_waves <family>` reads the rows the walk (`lab.grind`) kept, running none."""

from __future__ import annotations

import itertools
import json
import os
import statistics
import sys
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from desk import bars
from desk.spans import Timed
from desk.store import Bar
from lab import grid_bands_revert, grid_connors, grid_stoch_rsi, history_bars, universe
from lab.grid_search import LEG, MACD_SIGNAL_WAVES, Priced, day_of
from lab.worlds import YEAR

_TABLE = Path(__file__).with_suffix(".toml")
_BESIDE_RULES = grid_connors.CONNORS_WAVES | grid_stoch_rsi.STOCHASTIC_WAVES
_BESIDE_RULES |= grid_bands_revert.EMA_BAND_WAVES | MACD_SIGNAL_WAVES
WAVES = tomllib.loads(_TABLE.read_text("utf-8")) | _BESIDE_RULES  # bounded: one table
GRIDS = {f: tuple(map(tuple, wave["values"])) for f, wave in WAVES.items()}


def settings(family: str) -> list[tuple[int, ...]]:
    """Every setting of a family's neighbourhood that is a rule at all, in its grid's order."""
    keep, whole = WAVES[family].get("keep"), itertools.product(*GRIDS[family])
    if keep == "rising":
        return [s for s in whole if list(s) == sorted(set(s))]
    return [s for s in whole if not keep or (s[0] > s[1]) == (keep == "falling")]


class Figures(NamedTuple):
    """What one setting under one stop did; a trade still open is not counted."""

    yearly: float
    fall: float
    closed: int


Key = tuple[tuple[int, ...], str]
Got = dict[Key, Figures]  #: a setting and stop to its figures


def _kept(file: Path) -> tuple[Got, int]:
    """A line's figured rows and every try its file holds; a line still being written is not one."""
    got, tries = {}, 0
    with file.open(encoding="utf-8") as lines:
        next(lines, None)  # the key of the bars searched
        for line in lines:
            if not line.endswith("\n"):
                continue
            for setting, stop, trades, _, yearly, fall, *_ in json.loads(line):
                tries += 1
                if yearly is not None:
                    closed = sum(sold is not None for _, sold, *_ in trades)
                    got[tuple(setting), stop] = Figures(yearly, fall, closed)
    return got, tries


def named(file: Path) -> tuple[str, str, str]:
    """A kept file's family, its line as VENUE-SYMBOL and its frame. A symbol may hold a hyphen,
    so the last part is a frame only where it is one that is read; named for none, it is daily."""
    family, _, name = file.stem.partition("-")
    line, _, span = name.rpartition("-")
    if "-" in line and span in history_bars.READS:
        return family, line, span
    return family, name, bars.DAILY


def kept_files(folder: Path) -> list[tuple[Path, str, str]]:
    """A folder's kept files in the waves' order, a family that is no wave after them all and
    each family's by name, each with its line and frame as `named`; a file named for no line
    is none."""
    turn = {family: at for at, family in enumerate(WAVES)}
    kept = [(file, *named(file)) for file in sorted(folder.glob("*.jsonl"))]
    kept.sort(key=lambda each: turn.get(each[1], len(turn)))
    return [(file, line, span) for file, _, line, span in kept if "-" in line]


def holding(held: Sequence[Priced]) -> float:
    """What holding made a year, first open to last close, less both legs."""
    grown = float(held[-1].close) / float(held[0].open) * (1 - LEG) ** 2
    return float(grown ** (YEAR / len({day_of(b) for b in held}))) - 1


def _holdings(home: Path, span: str, names: Sequence[str]) -> dict[str, float]:
    """Each VENUE-SYMBOL's holding figure over its sealed bars of the span, on the research list
    or one of his lines; one whose prices are not held has none."""
    path = history_bars.database(home)
    if not bars.files(path)[bars.FIVE if span == bars.FIVE else bars.DAILY].is_file():
        return {}
    read = history_bars.reader(home, span, sealed=span == bars.DAILY)
    walked = (*universe.UNIVERSE, *universe.WATCHLIST)
    listed = {f"{line.venue}-{line.symbol}": line for line in walked}
    got = {}
    for name in listed.keys() & set(names):
        try:
            served = read(listed[name])
        except history_bars.NeverHeld:
            continue  # said as not known by the report
        held = [
            b for b in served if isinstance(b, Bar | Timed) and day_of(b) <= history_bars.SEALED_TO
        ]
        if held:
            got[name] = holding(held)
    return got


def _beside(made: float | None) -> str:
    return "holding the line " + ("not known" if made is None else f"{made:.1%} a year")


def _steadiest(family: str, yearly: Mapping[Key, float]) -> Key:
    """The setting whose worst, of itself and those a step off under its stop, is highest."""

    def worth(key: Key) -> tuple[bool, float, float]:
        setting, stop = key
        near = [
            yearly[other, stop]
            for at, (axis, here) in enumerate(zip(GRIDS[family], setting, strict=True))
            for step in (axis.index(here) - 1, axis.index(here) + 1)
            if 0 <= step < len(axis)
            and (other := (*setting[:at], axis[step], *setting[at + 1 :]), stop) in yearly
        ]
        return bool(near), min([yearly[key], *near]), yearly[key]

    return max(yearly, key=worth)


def _told(family: str, found: Mapping[str, Got], held: Mapping[str, float]) -> list[str]:
    """One time frame's words: the steadiest setting across the tickers, then three tickers' own."""
    declared = set(settings(family))
    near = {name: {k: v for k, v in got.items() if k[0] in declared} for name, got in found.items()}
    pooled: dict[Key, list[Figures]] = {}
    for got in near.values():
        for key, figures in got.items():
            pooled.setdefault(key, []).append(figures)
    middle = {
        k: statistics.median(f.yearly for f in v)
        for k, v in pooled.items()
        if len(v) * 2 > len(found)
    }
    if middle:
        key = _steadiest(family, middle)
        earned = sum(f.yearly > 0 for f in pooled[key])
        fall = statistics.median(f.fall for f in pooled[key])
        closed = statistics.median(f.closed for f in pooled[key])
        beside = [(got[key].yearly, held[n]) for n, got in near.items() if key in got and n in held]
        beaten = f"beat holding on {sum(made > hold for made, hold in beside)} of {len(beside)}"
        if unknown := len(pooled[key]) - len(beside):
            beaten = f"{beaten}, not known on {unknown}" if beside else "holding not known"
        said = [
            f"  all tickers: {key[0]} stop {key[1]}: {middle[key]:.1%} a year in the middle, "
            f"earned on {earned} of {len(pooled[key])} that tried it; "
            f"worst fall {fall:.1%} and {closed:g} closed trades in the middle; {beaten}"
        ]
    else:
        said = ["  all tickers: none ranked, no setting was worked out on more than half of them"]
    own = {}
    for name, got in near.items():
        if got:
            key = _steadiest(family, {k: f.yearly for k, f in got.items()})
            own[name] = key, got[key]
    for name, ((setting, stop), best) in sorted(own.items(), key=lambda p: -p[1][1].yearly)[:3]:
        said.append(
            f"  {name} on its own: {setting} stop {stop}: {best.yearly:.1%} a year; "
            f"worst fall {best.fall:.1%}, {best.closed} closed trades, {_beside(held.get(name))}"
        )
    return said


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.search_waves price_vs_ema_vs_time`: what the wave has found so far."""
    (family,) = argv
    if family not in WAVES:
        raise ValueError(f"{family}: is no wave of the search: one of {', '.join(WAVES)}")
    frames: dict[str, dict[str, Got]] = {}
    tries: dict[str, int] = {}
    home = Path(env["KESTREL2_DATA"])
    for file in sorted((home / "grind").glob(f"{family}-*.jsonl")):
        _, ticker, span = named(file)
        got, tried = _kept(file)
        if tried:
            frames.setdefault(span, {})[ticker] = got
            tries[span] = tries.get(span, 0) + tried
    if not frames:
        raise ValueError(f"{family}: the search has kept no result of this wave")
    said = [f"{family}: yearly returns after costs; each figure was chosen on its own days"]
    for span in sorted(frames, key=(bars.DAILY, *history_bars.READS).index):
        label = "daily" if span == bars.DAILY else span
        said.append(f"{label}: {len(frames[span])} tickers tried, {tries[span]} tries")
        said += _told(family, frames[span], _holdings(home, span, list(frames[span])))
    sys.stdout.write("\n".join(said) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
