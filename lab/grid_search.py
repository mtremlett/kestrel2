"""grid_search - ONE FAMILY'S WHOLE SEARCH OVER ONE LINE: every setting of the family with each of
his three stops, bought at the next bar's open and sold at the open after the bar that decides,
after costs; each setting's rows kept in a file as it goes, so a stopped search carries on.

A family is a rule in the fast engine's shape (`grid.follow`): whether it would enter if out and
stay if in after every bar. The first is his EMA_CROSS: buy when the fast exponential average of
the close closes over the slow, sell when it closes under (the desk's `ema_9_21` at any lengths),
each average seeded with the plain mean of its first closes. No bar of the sealed year is read.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np

from desk.store import Bar
from lab import grid, history_bars
from lab.judge_book import FULL, POUNDS
from lab.presets import STOP_BLOCKS, Overlay

Trade = tuple[int, int | None, Decimal, Decimal | None]  #: bought, sold, paid, got
Setting = tuple[int, ...]
Rule = Callable[[Setting], tuple[grid.Bools, grid.Bools]]  #: a family's enter and stay at a setting
#: The part of a trade's value paid on each side: the desk's commission and half spread for a
#: pound line (its floor, a matter of the trade's size, is not a part of a pound's gain).
PAID_A_SIDE = (POUNDS[0] + POUNDS[2]) / FULL


@dataclass(frozen=True)
class Row:
    """One setting under one stop: its trades, yearly gain, worst fall and Sharpe, all after
    costs; `gain` is what a pound became, less one, by its trades sold (one open adds none)."""

    setting: Setting
    stop: str
    trades: tuple[Trade, ...]
    gain: float
    yearly: float
    fall: float
    sharpe: float


@dataclass(frozen=True)
class Found:
    """Every row the search's file holds, in the order tried, and how many they are."""

    rows: tuple[Row, ...]
    tried: int


def _ema(close: grid.Floats, size: int) -> grid.Floats:
    """The exponential average after each close, NaN until `size` closes have seeded it."""
    out = np.full(len(close), np.nan)
    if len(close) < size:
        return out
    value, weight = float(close[:size].mean()), 2 / (size + 1)
    out[size - 1] = value
    for n in range(size, len(close)):
        value += (float(close[n]) - value) * weight
        out[n] = value
    return out


def _ema_cross(close: grid.Floats) -> Rule:
    """EMA_CROSS on these closes: each length's average worked out once, for every setting."""
    averages: dict[int, grid.Floats] = {}

    def rule(setting: Setting) -> tuple[grid.Bools, grid.Bools]:
        for n in setting:
            if n not in averages:
                averages[n] = _ema(close, n)
        fast, slow = (averages[n] for n in setting)
        with np.errstate(invalid="ignore"):  #: NaN, an average not yet seeded, compares False
            above = fast > slow
        was = np.concatenate(([True], above[:-1]))  #: no bar before the first: not a cross
        known = np.concatenate(([False], ~np.isnan(slow[:-1])))
        return above & ~was & known, fast >= slow

    return rule


#: Each family: its rule on a line's closes, and every setting of its range.
FAMILIES: dict[str, tuple[Callable[[grid.Floats], Rule], tuple[Setting, ...]]] = {
    "ema_cross": (
        _ema_cross,
        tuple((f, s) for f in range(5, 202) for s in range(f + 1, 202)),
    )
}


def _trades(held: grid.Bools, bars: Sequence[Bar]) -> tuple[Trade, ...]:
    """Each trade at the open of the bar after the one that decided it; a sale not yet made None."""
    out: list[Trade] = []
    for buy, sell in grid.trades(held):
        if buy + 1 < len(bars):
            sold = sell + 1 if sell is not None and sell + 1 < len(bars) else None
            got = None if sold is None else bars[sold].open
            out.append((buy + 1, sold, bars[buy + 1].open, got))
    return tuple(out)


def _row(setting: Setting, stop: Overlay, trades: tuple[Trade, ...], bars: Sequence[Bar]) -> Row:
    """The row of these trades: a pound's value after every bar, marked at its close while held."""
    close = np.array([float(b.close) for b in bars])
    value, cash, start = np.ones(len(bars)), 1.0, 0
    for bought, sold, paid, got in trades:
        value[start:bought] = cash
        end, held = len(bars) if sold is None else sold, cash / (1 + PAID_A_SIDE) / float(paid)
        value[bought:end] = held * close[bought:end]
        start = end
        if got is not None:
            cash = held * float(got) * (1 - PAID_A_SIDE)
    value[start:] = cash
    years = max((bars[-1].day - bars[0].day).days, 1) / 365.25  #: the days of a calendar year
    moves = value[1:] / value[:-1] - 1
    spread = float(moves.std())
    sharpe = float(moves.mean()) / spread * math.sqrt(len(moves) / years) if spread else 0.0
    fall = float((1 - value / np.maximum.accumulate(value)).max())
    return Row(setting, stop.value, trades, cash - 1, cash ** (1 / years) - 1, fall, sharpe)


def _rows(family: str, bars: Sequence[Bar], todo: Sequence[Setting]) -> Iterator[list[Row]]:
    """Each setting's rows, one under each of his stops, in the order given."""
    p = grid.prices(bars)
    rule = FAMILIES[family][0](p.close)
    for setting in todo:
        made = rule(setting)
        yield [_row(setting, s, _trades(grid.stopped(made, p, s), bars), bars) for s in STOP_BLOCKS]


def _key(family: str, bars: Sequence[Bar]) -> str:
    """The family and the bars a file's rows were made from."""
    told = repr([(b.day, b.open, b.high, b.low, b.close) for b in bars]).encode()
    return f"{family} {hashlib.sha256(told).hexdigest()}"


def _read(file: Path, key: str) -> list[Row]:
    """The rows a file holds, refused if they were made from another family or other bars."""
    if not file.is_file():
        return []
    with file.open(encoding="utf-8") as lines:
        if next(lines, "").rstrip("\n") != key:
            raise ValueError(f"{file}: made from other bars or another family, not carried on")
        return [_parsed(json.loads(line)) for line in lines]


def _parsed(raw: dict[str, Any]) -> Row:
    """One kept row as it was made."""
    trades = tuple(
        (b, s, Decimal(p), None if g is None else Decimal(g)) for b, s, p, g in raw["trades"]
    )
    return Row(**{**raw, "setting": tuple(raw["setting"]), "trades": trades})


def search(
    family: str,
    bars: Sequence[Bar],
    settings: Sequence[Setting] | None,
    file: Path,
    most: int | None = None,
) -> Found:
    """Try each setting (every one of the family if None) not already in `file`, at most `most` of
    them, keeping each one's rows there as it goes; print how many settings a second."""
    if bars and max(b.day for b in bars) > history_bars.SEALED_TO:
        raise ValueError(f"a bar after {history_bars.SEALED_TO}: the sealed year is never read")
    key = _key(family, bars)
    rows = _read(file, key)
    done = {(r.setting, r.stop) for r in rows}
    todo = [
        s
        for s in (FAMILIES[family][1] if settings is None else settings)
        if (s, Overlay.FIXED.value) not in done
    ]
    todo = todo[:most] if most is not None else todo
    if not file.is_file():
        file.write_text(key + "\n", encoding="utf-8")
    began = time.perf_counter()
    with file.open("a", encoding="utf-8") as out:
        for made in _rows(family, bars, todo):
            out.write("".join(json.dumps(asdict(r), default=str) + "\n" for r in made))
            out.flush()
            rows.extend(made)
    took = max(time.perf_counter() - began, 1e-9)
    rate = len(todo) / took
    sys.stdout.write(f"{family}: {len(todo)} settings in {took:.1f} s, {rate:.0f} a second\n")
    return Found(tuple(rows), len(rows))
