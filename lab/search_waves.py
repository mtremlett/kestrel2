"""search_waves - THE SEARCH IN WAVES, AN INDICATOR AT A TIME, PRICE AGAINST THE EMA FIRST (RB-1114)
A wave is one family of `search_waves.toml`: every line gets its whole neighbourhood of settings on
every time frame before the next family starts. Each line, and one equal-share book of them all, is
judged alike: on the first two thirds of the days the plateau rule picks a centre among settings
passing the first rung's marks by their days' errors; the last third asks again. No sealed bar."""

from __future__ import annotations

import hashlib
import io
import itertools
import json
import os
import sqlite3
import sys
import tomllib
from collections.abc import Callable, Mapping, Sequence
from contextlib import closing, suppress
from datetime import UTC, date, datetime, time
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk import orders, rollup
from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from lab import cell, grid_finds, grid_queue, grid_search, grind, history_bars, judge_luck, rung
from lab.grid_search import Priced, Trade, marked
from lab.history_bars import SEALED_TO, NeverHeld
from lab.known_answers import quiet
from lab.presets import STOP_BLOCKS
from lab.universe import UNIVERSE

Reader = Callable[[Line], Sequence[Priced]]
Numbers = NDArray[Any]
STOP_NAMES = tuple(stop.value for stop in STOP_BLOCKS)
WAVES = tomllib.loads(Path(__file__).with_suffix(".toml").read_text("utf-8"))  # bounded: one table
GRIDS = {f: tuple(map(tuple, wave["values"])) for f, wave in WAVES.items()}
ALL_LINES = "pooled universe"  #: the name a find of every line at once goes on under
SAVE_AT = 4000  #: settings tried between two saves
FEWEST_BARS = 300  #: a line with fewer cannot make thirty trades in each stretch: passed over


def settings(family: str) -> list[tuple[int, ...]]:
    """Every setting of a family's neighbourhood that is a rule at all, in its grid's order."""
    keep, whole = WAVES[family].get("keep"), itertools.product(*GRIDS[family])
    if keep == "rising":
        return [s for s in whole if list(s) == sorted(set(s))]
    return [s for s in whole if not keep or (s[0] > s[1]) == (keep == "falling")]


class Centre(NamedTuple):
    """A plateau's centre, its picking days' errors, and its later years beside holding's."""

    setting: tuple[int, ...]
    stop: str
    errors: float
    kind: str  #: find, lead or refused (`grid_finds.Kind`)
    later: tuple[float, float]  #: a year, and the worst fall
    holding: tuple[float, float]

    @property
    def beat(self) -> bool:
        """It earned again on the later years, and more than holding."""
        return self.kind != grid_finds.Kind.REFUSED.value and self.later > self.holding

    def __str__(self) -> str:
        own, held = (f"{yearly:+.1%} a year, worst fall {fall:.0%}" for yearly, fall in self[4:])
        return f"{self.setting} {self.stop} stop, later {own}, holding {held} ({self.kind})"


class Book(NamedTuple):
    """The gains after costs of every line in it: a row a day, a column a setting and stop."""

    days: Numbers
    lines: Numbers  #: how many lines had the day, a column a stop: one it could not call is out
    holding: Numbers  #: those lines' own gains, a column a stop
    gains: Numbers
    trades: Numbers  #: each column's closed trades, of the picking and of the later days

    def join(self, other: Book) -> Book:
        """Both books in one."""
        days = np.union1d(self.days, other.days)
        summed = [np.zeros((len(days), part.shape[1]), np.float32) for part in self[1:4]]
        for book in (self, other):
            for whole, part in zip(summed, book[1:4], strict=True):
                whole[np.searchsorted(days, book.days)] += part
        return Book(days, summed[0], summed[1], summed[2], self.trades + other.trades)


def look(family: str, bars: Sequence[Priced]) -> Book:
    """One line's book: every setting of the family under each stop, by the one engine."""
    grid_search.refuse_sealed(bars)
    prices = [bar.open for bar in bars]
    opens, closes = np.array([(float(b.open), float(b.close)) for b in bars]).T
    of_bar = np.array([grid_search.day_of(bar).toordinal() for bar in bars])
    days, starts = np.unique(of_bar, return_index=True)
    cut, asked, stops = days[len(days) * 2 // 3], settings(family), len(STOP_NAMES)
    gains = np.zeros((len(days), len(asked) * stops), np.float32)
    trades, called = np.zeros((2, gains.shape[1]), np.int64), np.ones(gains.shape[1], np.float32)

    def by_day(made: Sequence[Trade]) -> Numbers:
        return np.asarray(np.multiply.reduceat(1 + marked(made, opens, closes), starts) - 1)

    for at in range(0, len(asked), grid_search.TOGETHER):
        block = cell.family(family, bars, asked[at : at + grid_search.TOGETHER])
        for n, decided in enumerate((d for each in block for d in each.values()), at * stops):
            if isinstance(decided, str):
                called[n % stops :: stops] = 0
                continue
            made = grid_search.trades_of(decided, prices)
            gains[:, n] = by_day(made)
            closed = [(of_bar[b], of_bar[s]) for b, s, *_ in made if s is not None]
            trades[:, n] = sum(s < cut for _, s in closed), sum(b >= cut for b, _ in closed)
    lines = np.tile(called[:stops], (len(days), 1))
    held = by_day([(0, len(bars) - 1, prices[0], prices[-1])])[:, None] * lines
    return Book(days, lines, held, gains * called, trades * called)


def _made(gains: Numbers, days: Numbers) -> tuple[float, float]:
    """A yearly return by the calendar, and the worst fall."""
    worth = np.cumprod(1 + gains)
    fall = float((1 - worth / np.maximum.accumulate(np.r_[1.0, worth])[1:]).max())
    return float(worth[-1]) ** (365.25 / (int(days[-1]) - int(days[0]) + 1)) - 1, fall


def surface(family: str, line: Line, gains: Numbers, trades: Numbers) -> dict[Any, rung.Verdict]:
    """The first rung's marks on each setting's days, as the plateau rule reads them."""
    out = {}
    for setting, days, made in zip(settings(family), gains.T, trades, strict=True):
        errors = Decimal(f"{judge_luck.stand(days) if np.ptp(days) > 0 else 0:.6f}")
        named = cell.Cell(grid_queue.NAMING_FAMILY, line, date.min, date.max)
        object.__setattr__(named, "strategy", f"{family}{setting}")
        key, answer = cell.Key(named, "waves", "waves"), rung.decide(int(made), errors)
        out[setting] = rung.Verdict(key, orders.BROKER, (), errors, answer, ())
    return out


def centres(family: str, book: Book, line: Line, frame: str) -> list[Centre]:
    """Each stop's plateau in a book, the surest first; `line` only names the verdicts."""
    found = []
    for n, stop in enumerate(STOP_NAMES):
        held = book.lines[:, n] > 0
        days, lines, cut = book.days[held], book.lines[held, n], int(held.sum()) * 2 // 3
        if cut < 6:
            continue
        mean = book.gains[held][:, n :: len(STOP_NAMES)] / lines[:, None].astype(float)
        picking, later = (
            surface(family, line, part, book.trades[k, n :: len(STOP_NAMES)])
            for k, part in enumerate((mean[:cut], mean[cut:]))
        )
        judged = grid_finds.judge(GRIDS[family], picking, later, frame)
        if judged.setting is not None:
            setting = tuple(map(int, judged.setting))
            own = _made(mean[cut:, settings(family).index(setting)], days[cut:])
            beside = _made((book.holding[held, n] / lines)[cut:], days[cut:])
            errors = float(picking[setting].t or 0)
            found.append(Centre(setting, stop, errors, judged.kind.value, own, beside))
    return sorted(found, key=lambda c: -c.errors)


class Wave:
    """One family on one time frame: its book and each line's plateaus (None: too few bars)."""

    def __init__(self, file: Path, family: str, frame: str) -> None:
        asking = (GRIDS[family], STOP_NAMES, grid_search.LEG, SEALED_TO)
        self.name = f"{family} {frame} {hashlib.sha256(repr(asking).encode()).hexdigest()[:8]}"
        self.file, self.family, self.frame = file, family, frame
        self.book: Book | None = None
        self.said: dict[str, list[Centre] | None] = {}
        with closing(sqlite3.connect(file)) as kept, kept:
            kept.execute("CREATE TABLE IF NOT EXISTS wave (name PRIMARY KEY, said, book)")
            for said, book in kept.execute("SELECT said, book FROM wave WHERE name=?", [self.name]):
                with np.load(io.BytesIO(book)) as arrays:
                    self.book = Book(**arrays) if arrays.files else None
                for line, own in json.loads(said).items():
                    self.said[line] = own and [Centre(tuple(c[0]), *c[1:]) for c in own]

    def save(self) -> None:
        """Keep it all in one transaction: whole, or as it last was."""
        out = io.BytesIO()
        np.savez(out, **(self.book._asdict() if self.book else {}))
        with closing(sqlite3.connect(self.file)) as kept, kept:
            row = [self.name, json.dumps(self.said), out.getvalue()]
            kept.execute("INSERT OR REPLACE INTO wave VALUES (?, ?, ?)", row)

    def walk(self, lines: Sequence[Line], reader: Reader, most: int) -> int:
        """Look at lines not yet looked at until `most` settings are tried; how many were."""
        tried = saved = 0
        for line in lines:
            if tried >= most or (name := f"{line.venue}-{line.symbol}") in self.said:
                continue
            bars: Sequence[Priced] = ()
            with suppress(NeverHeld):
                bars = reader(line)
            self.said[name] = None
            if len(bars) >= FEWEST_BARS:
                own = look(self.family, bars)
                self.said[name] = centres(self.family, own, line, self.frame)
                self.book = self.book.join(own) if self.book else own
                tried += len(settings(self.family))
            if tried - saved >= SAVE_AT:
                self.save()
                saved = tried
        self.save()
        return tried

    @property
    def looked(self) -> int:
        """The lines tried."""
        return sum(own is not None for own in self.said.values())

    def found(self) -> list[tuple[str, Centre]]:
        """Every plateau: of all the lines together, then each line's, those that beat first."""
        both = centres(self.family, self.book, UNIVERSE[0], self.frame) if self.book else []
        own = [(name, c) for name, each in self.said.items() for c in each or ()]
        own.sort(key=lambda e: (not e[1].beat, -e[1].errors))
        return [(f"{self.frame} {name}:", c) for name, c in [(ALL_LINES, c) for c in both] + own]


def page(waves: Sequence[Wave], asked: int) -> str:
    """A wave's three lines, then every plateau of each time frame beside holding."""
    found = [each for w in waves for each in w.found()]
    both = sorted((e for e in found if ALL_LINES in e[0]), key=lambda e: -e[1].errors)
    beat = dict.fromkeys(name for name, c in found if c.beat and ALL_LINES not in name)
    whole = "whole" if all(len(w.said) == asked for w in waves) else "NOT YET WHOLE"
    looked = ", ".join(f"{w.looked} on {w.frame} bars" for w in waves)
    each, stops = len(settings(waves[0].family)), len(STOP_NAMES)  #: and once more on all together
    tries = sum((w.looked + 1) * each * stops for w in waves if w.looked)
    lines = [
        f"{waves[0].family}, {whole}: {each} settings by {stops} stops; of {asked} lines {looked}; "
        f"{tries:,} tries",
        f"One setting for every line: {' '.join(map(str, both[0])) if both else 'no plateau'}",
        f"Ticker by ticker: {len(found) - len(both)} plateaus; earned again and beat holding: "
        f"{len(beat)} {' '.join(beat)}",
        "After costs, on lines listed today: failed companies are missing, so holding looks better",
    ]
    return "\n".join(lines + [f"{name} {c}" for name, c in found])


def walk(lines: Sequence[Line], readers: Mapping[str, Reader], home: Path, most: int) -> str:
    """Carry the waves on, one family whole before the next, and say each wave touched."""
    said: list[str] = []
    (home / "waves").mkdir(exist_ok=True)
    for family in GRIDS:
        waves = [Wave(home / "waves" / "waves.db", family, frame) for frame in readers]
        if all(len(w.said) == len(lines) for w in waves):
            continue
        for wave, reader in zip(waves, readers.values(), strict=True):
            most -= wave.walk(lines, reader, most)
        words = page(waves, len(lines))
        (home / "waves" / f"{family}.txt").write_text(words, encoding="utf-8")
        said += words.split("\n")[:3]
        if most <= 0:
            break
    return "\n".join(said or ["every wave is whole"])


def weeks(daily: Callable[[Line], Sequence[Bar]], line: Line) -> list[Timed]:
    """Whole weeks of the sealed day bars, by the desk's one builder: the store holds few."""
    candles = []
    for b in daily(line):
        at = datetime.combine(b.day, time(), UTC)
        candles.append(rollup.Candle(at, b.open, b.high, b.low, b.close, b.volume, ""))
    built = rollup.weekly(line.venue, candles)
    return [Timed("1wk", c.start, c.open, c.high, c.low, c.close, c.volume) for c in built]


def sealed(read: Callable[[Line], Sequence[object]], line: Line) -> list[Timed]:
    """A line's bars of a shorter span, none of the sealed year."""
    return [b for b in read(line) if isinstance(b, Timed) and b.start.date() <= SEALED_TO]


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.search_waves 20000`: about that many settings, at low priority."""
    quiet()
    home = Path(env["KESTREL2_DATA"])
    daily = history_bars.Daily(history_bars.database(home), sealed=True)
    spans = {n: partial(sealed, history_bars.reader(home, n)) for n in ("1h", "30m", "15m")}
    readers: dict[str, Reader] = {"daily": daily, **spans, "1wk": partial(weeks, daily)}
    sys.stdout.write(walk(grind.order(UNIVERSE), readers, home, int(argv[0])) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
