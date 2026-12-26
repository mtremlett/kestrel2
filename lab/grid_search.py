"""grid_search - ONE COMMAND SEARCHES A WHOLE FAMILY OF SETTINGS OVER ONE LINE, AND CARRIES ON.

RB-823 (his search list of 22, 23 and 25 Dec 2026 had no command that ran it). Every setting of a
family's range is tried by the fast engine (`lab.grid`) under each of his three stops
(`presets.STOP_BLOCKS`): bought at the open of the bar after the one that decided it, sold alike,
each leg paying the desk's cost table for a pound line (`judge_book.Costs`) on the paper desk's
capital. A setting's rows are one line of the file, written as it ends, so a stopped search called
again carries on from the first setting the file lacks and ends with an unbroken one's rows. A bar
of the sealed last year (`history_bars.SEALED_TO`) is refused, and no bar of it is read."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import numpy as np

from desk import command
from desk.store import Bar
from lab import grid, history_bars, judge_book, universe
from lab.presets import STOP_BLOCKS, Overlay
from lab.worlds import YEAR

Family = Callable[[grid.Prices, Sequence[tuple[int, ...]]], tuple[grid.Bools, grid.Bools]]
FAMILIES: Mapping[str, Family] = {"ema_cross": grid.ema_cross}
#: Each family's whole range: EMA_CROSS's fast and slow from 5 to 201, fast below slow (19,306).
WHOLE_RANGES = {"ema_cross": tuple((f, s) for f in range(5, 202) for s in range(f + 1, 202))}
STAKE = int(command.CAPITAL * 100)  #: the pence each leg trades, so the table's floor is met
LEG = judge_book.Costs().of(STAKE) / STAKE  #: a leg's every cost, a part of what it trades
TOGETHER = 200  #: settings whose averages are worked out together

Trade = tuple[int, int | None, Decimal, Decimal | None]  #: bar bought, bar sold, their two opens


class Row(NamedTuple):
    """One setting under one stop. A trade still open at the last bar is listed but not counted:
    what it fetches is not known. A setting floating point cannot call is `refused`, unfigured."""

    setting: tuple[int, ...]
    stop: str
    trades: tuple[Trade, ...]
    gain: float | None  #: what a pound became, less one, after costs
    yearly: float | None  #: that gain a year, compounded
    fall: float | None  #: the worst fall from a high, 0.1 for a tenth
    sharpe: float | None  #: a year's, None where the days never varied
    refused: str = ""


class Searched(NamedTuple):
    """Every row the file holds, in the order tried, and how many there are."""

    rows: tuple[Row, ...]
    tried: int


def _trades(held: grid.Bools, opens: Sequence[Decimal]) -> tuple[Trade, ...]:
    """Each trade at the open after its deciding bar; one decided on the last bar is not made."""
    last, out = len(opens) - 1, []
    for b, s in grid.trades(held):
        if b < last:
            sold = None if s is None or s == last else s + 1
            out.append((b + 1, sold, opens[b + 1], None if sold is None else opens[sold]))
    return tuple(out)


def _row(setting: tuple[int, ...], stop: Overlay, held: grid.Bools, bars: Sequence[Bar]) -> Row:
    """The row of one setting's position after every bar, its days marked at each close."""
    trades = _trades(held, [bar.open for bar in bars])
    opens, closes = (np.array([float(getattr(b, k)) for b in bars]) for k in ("open", "close"))
    grows = np.ones(len(bars))
    for bought, sold, _, _ in trades:
        if sold is not None:
            grows[bought] = (1 - LEG) * closes[bought] / opens[bought]
            grows[bought + 1 : sold] = closes[bought + 1 : sold] / closes[bought : sold - 1]
            grows[sold] = (1 - LEG) * opens[sold] / closes[sold - 1]
    worth = np.cumprod(grows)
    gain, days = float(worth[-1]) - 1, grows - 1
    spread = float(days.std())
    return Row(
        setting,
        stop.value,
        trades,
        gain,
        (1 + gain) ** (YEAR / len(bars)) - 1,
        float((1 - worth / np.maximum.accumulate(np.r_[1.0, worth])[1:]).max()),
        float(days.mean()) / spread * YEAR**0.5 if spread > 0 else None,
    )


def _rows(family: str, bars: Sequence[Bar], settings: Sequence[tuple[int, ...]]) -> list[Row]:
    """Each setting's rows, a stop each; a batch floating point cannot call is tried one by one."""
    p = grid.prices(bars)
    try:
        enter, stay = FAMILIES[family](p, settings)
    except grid.TooClose as fault:
        if len(settings) > 1:
            return [row for one in settings for row in _rows(family, bars, [one])]
        return [
            Row(tuple(settings[0]), s.value, (), None, None, None, None, str(fault))
            for s in STOP_BLOCKS
        ]
    out = []
    for n, setting in enumerate(settings):
        for stop in STOP_BLOCKS:
            try:
                held = grid.overlaid((enter[n], stay[n]), p, stop)
            except grid.TooClose as fault:
                out.append(Row(tuple(setting), stop.value, (), None, None, None, None, str(fault)))
                continue
            out.append(_row(tuple(setting), stop, held, bars))
    return out


def _read(file: Path, key: str) -> list[Row]:
    """The rows the file holds; one written for other bars or another family is refused."""
    if not file.is_file():
        file.write_text(json.dumps(key) + "\n", encoding="utf-8")
    with file.open(encoding="utf-8") as lines:
        if (head := json.loads(next(lines))) != key:
            raise ValueError(f"{file}: written for {head}, not {key}: carry on refused")
        return [
            Row(tuple(s), stop, tuple((b, d, Decimal(p), _price(g)) for b, d, p, g in t), *rest)
            for line in lines
            for s, stop, t, *rest in json.loads(line)
        ]


def _price(text: str | None) -> Decimal | None:
    """A sale's price read back: None for a trade still open."""
    return None if text is None else Decimal(text)


def _line(rows: Sequence[Row]) -> str:
    """One setting's rows as a line of the file, every price kept whole as text."""
    kept = [
        (
            r.setting,
            r.stop,
            [(b, d, str(p), None if g is None else str(g)) for b, d, p, g in r.trades],
            *r[3:],
        )
        for r in rows
    ]
    return json.dumps(kept) + "\n"


def search(
    family: str,
    bars: Sequence[Bar],
    settings: Sequence[tuple[int, ...]],
    file: Path,
    most: int | None = None,
) -> Searched:
    """Try each setting the file lacks, `most` of them at the most, keeping each one's rows in the
    file as it ends; give back every row the file holds. It says how many settings a second."""
    if sealed := [bar.day for bar in bars if bar.day > history_bars.SEALED_TO]:
        raise ValueError(
            f"{sealed[0]}: inside the sealed last year, after {history_bars.SEALED_TO}"
        )
    key = f"{family} {hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}"
    done = {row.setting for row in _read(file, key)}
    left = [s for s in settings if tuple(s) not in done][:most]
    started = time.monotonic()
    for at in range(0, len(left), TOGETHER):
        made = _rows(family, bars, left[at : at + TOGETHER])
        with file.open("a", encoding="utf-8") as out:
            out.writelines(
                _line(made[n : n + len(STOP_BLOCKS)]) for n in range(0, len(made), len(STOP_BLOCKS))
            )
    rate = len(left) / max(time.monotonic() - started, 1e-9)
    sys.stdout.write(f"{family}: {len(left)} settings tried, {rate:,.1f} settings a second\n")
    rows = tuple(_read(file, key))
    return Searched(rows, len(rows))


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_search ema_cross VUSA`: the family's whole range over the line's
    sealed daily bars, its file in the data folder, carried on where it was stopped."""
    family, symbol = argv
    home = Path(env["KESTREL2_DATA"])
    line = {each.symbol: each for each in universe.UNIVERSE}[symbol]
    bars = history_bars.Daily(history_bars.database(home), sealed=True)(line)
    file = home / "grid_search" / f"{family}-{line.venue}-{symbol}.jsonl"
    file.parent.mkdir(exist_ok=True)
    found = search(family, bars, WHOLE_RANGES[family], file)
    sys.stdout.write(
        f"{found.tried} rows of {len(WHOLE_RANGES[family]) * len(STOP_BLOCKS)} in {file}\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
