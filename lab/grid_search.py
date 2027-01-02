"""grid_search - ONE COMMAND SEARCHES A WHOLE FAMILY OF SETTINGS OVER ONE LINE, AND CARRIES ON.

RB-823 (his search list of 22, 23 and 25 Dec 2026 had no command that ran it). Every setting of a
family's range is tried by the fast engine, read through the cell (`cell.family`), under each of his
three stops (`presets.STOP_BLOCKS`): bought at the open of the bar after the one that decided it,
sold alike, each leg paying the desk's cost table for a pound line (`judge_book.Costs`) on the paper
desk's capital. A setting's rows are one line of the file, written as it ends, so a stopped search
called again carries on from the first setting the file lacks and ends with an unbroken one's rows.
A last line cut short (RB-1239) is not read, and is cut off before the next is written.
A bar of the sealed last year (`history_bars.SEALED_TO`) is refused, and no bar of it is read.
Hourly bars are searched alike (RB-995), an hour by the day it starts; a year is counted in the
days the bars cover, its Sharpe in the bars those days make.
His MACD is tried two ways: the zero cross, and the MACD line over its signal line (RB-956), which
takes his signal lengths of 5 to 12 as 28,800 settings of fast 5 to 12, slow 20 to 60 by 5,
signal 5 to 12 and trend EMA 5 to 201 by 4, each a try under his three stops.
His Bollinger reversion over its EMA is tried at widths of 1.5, 1.7 and 2.0 deviations: 1.7 is
added to his two, because a wave cannot judge a setting's neighbours with only two values."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time as timer
from collections.abc import Iterator, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk import bars as store
from desk import command
from desk.lines import LINES, STUDIED, Line
from desk.spans import EPOCH, Timed
from desk.store import Bar
from lab import cell, history_bars, judge_book, universe
from lab.presets import STOP_BLOCKS
from lab.worlds import YEAR

#: Each family the fast engine answers (`cell.FAMILIES`), its whole range, none over 100,000:
#: ema_cross fast and slow 5 to 201, fast below slow (19,306); roc length 1 to 250 by level 0 to 20
#: per cent (5,250); ichimoku short 3 to 30 by 3, middle 10 to 100 by 6 and long 20 to 200 by 10,
#: each above the one before (spaced: every span would pass 100,000); parabolic_sar step 1 to 20
#: and ceiling 10 to 50 hundredths, ceiling not below step (820); obv average length 2 to 250;
#: the four mean reversions of their own files (z-score tenths, RSI range,
#: stochastic RSI, money flow) at his whole ranges; his Bollinger band mean reversion whole (band
#: 10 to 40, low 10 to 30 per cent, run 1 to 4, high 60 to 90: 80,724). Spaced, each whole range
#: passing 100,000: RSI mean reversion (length 7 to 21, trend 5 to 201 by 2, buy 30 to 45 and sell
#: 55 to 75 by 5: 29,700); EMA pullback and reclaim (trend over entry, both 5 to 201 by 4, RSI 7 to
#: 21 by 7, its max 55 to 75 by 5: 18,375); RSI momentum (exit under trend, both 5 to 201 by 8, RSI
#: 7 to 21 by 7, buy 45 to 60 by 5, sell 65 to 85 by 5: 18,000). RB-956: Williams %R length 5 to 30,
#: buy and sell levels each 5 to 15 and 20, 30 per cent in from the range's end (4,394: his -90,
#: -80, -70 and -30, -20, -10 are 10, 20, 30, added to the 3,146 before); stochastic RSI two
#: lengths, RSI 7 to 21, buy 10, 20, 30, sell 70, 80, 90 and stochastic length 7 to 21 (2,025).
_WILLIAMS_LEVELS = (*range(5, 16), 20, 30)
#: RB-956: the MACD line over its signal in waves (`lab.search_waves`), a sparse neighbourhood
MACD_SIGNAL_WAVES = {
    "macd_signal_cross": {
        "values": [[5, 7, 9, 12], [20, 30, 40, 60], [5, 7, 9, 12], [5, 25, 53, 101, 149, 201]]
    },
}
WHOLE_RANGES: dict[str, tuple[tuple[int, ...], ...]] = {
    "ema_cross": tuple((f, s) for f in range(5, 202) for s in range(f + 1, 202)),
    "roc": tuple((n, level) for n in range(1, 251) for level in range(21)),
    "ichimoku": tuple(
        (a, b, c)
        for a in range(3, 31, 3)
        for b in range(10, 101, 6)
        for c in range(20, 201, 10)
        if a < b < c
    ),
    "parabolic_sar": tuple((s, c) for s in range(1, 21) for c in range(10, 51) if c >= s),
    "obv": tuple((n,) for n in range(2, 251)),
    "connors_double_7": tuple((i, o) for i in range(2, 31) for o in range(2, 31)),
    "connors_three_day_high_low": tuple((r, o) for r in range(1, 8) for o in range(2, 31)),
    "connors_rsi2": tuple((b, o) for b in range(2, 31) for o in range(2, 31)),
    "connors_percent_b": tuple(
        (low, run, high) for low in range(5, 31) for run in range(1, 6) for high in range(50, 91)
    ),
    "super_trend": tuple((n, m) for n in range(7, 22) for m in (20, 25, 30, 35)),
    "rel_volume_breakout": tuple(
        (n, tenths, h)
        for n in range(5, 51, 5)
        for tenths in range(12, 31, 3)
        for h in range(5, 61, 5)
    ),
    "triple_ema_stack": tuple(
        (a, b, c)
        for a in range(5, 202, 4)
        for b in range(a + 4, 202, 4)
        for c in range(b + 4, 202, 4)
    ),
    "price_vs_ema_vs_time": tuple((n,) for n in range(5, 202)),
    "donchian_breakout": tuple(
        (hi, lo, n) for hi in range(10, 81, 2) for lo in range(8, 81, 2) for n in range(5, 202, 10)
    ),
    "keltner_breakout": tuple(
        (n, days, mult) for n in range(5, 202) for days in range(10, 21) for mult in (15, 20, 25)
    ),
    "bb_squeeze_breakout": tuple(
        (n, look, k) for n in range(10, 41) for look in range(10, 41) for k in (15, 20, 25)
    ),
    "macd_zero_cross": tuple(
        (f, s, t) for f in range(5, 13) for s in range(20, 61) for t in range(5, 202)
    ),
    "macd_signal_cross": tuple(
        (f, s, g, t)
        for f in range(5, 13)
        for s in range(20, 61, 5)
        for g in range(5, 13)
        for t in range(5, 202, 4)
    ),
    "cci_trend": tuple(
        (n, level, avg)
        for n in range(10, 31)
        for level in range(50, 101, 25)
        for avg in range(5, 202)
    ),
    "cci_mean_revert": tuple(
        (n, buy, sell)
        for n in range(10, 31)
        for buy in range(100, 151, 25)
        for sell in range(50, 101, 25)
    ),
    "rsi_trend_50": tuple((n, avg) for n in range(7, 22) for avg in range(5, 202)),
    "ema_distance_revert": tuple((n, pct) for n in range(5, 202) for pct in range(5, 21, 5)),
    "williams_r": tuple(
        (n, low, high)
        for n in range(5, 31)
        for low in _WILLIAMS_LEVELS
        for high in _WILLIAMS_LEVELS
    ),
    "z_score_mean_revert": tuple(
        (n, z_in, z_out)
        for n in range(20, 121)
        for z_in in range(5, 26)
        for z_out in (0, 5, 10, 15)
    ),
    "rsi_range_grid": tuple(
        (n, under, over) for n in range(5, 56) for under in range(1, 41) for over in range(60, 91)
    ),
    "stoch_rsi_revert": tuple(
        (n, buy, sell) for n in range(7, 22) for buy in (10, 20, 30) for sell in (70, 80, 90)
    ),
    "stoch_rsi_two_lengths": tuple(
        (n, buy, sell, window)
        for n in range(7, 22)
        for buy in (10, 20, 30)
        for sell in (70, 80, 90)
        for window in range(7, 22)
    ),
    "mfi_revert": tuple(
        (n, buy, sell) for n in range(7, 22) for buy in (20, 30, 40) for sell in (60, 70, 80)
    ),
    "bbands_mean_revert": tuple(
        (n, low, run, high)
        for n in range(10, 41)
        for low in range(10, 31)
        for run in range(1, 5)
        for high in range(60, 91)
    ),
    "bbands_ema_revert": tuple(
        (n, tenths, length)
        for n in range(10, 31)
        for tenths in (15, 17, 20)
        for length in range(5, 202)
    ),
    "rsi_mean_revert": tuple(
        (n, trend, buy, sell)
        for n in range(7, 22)
        for trend in range(5, 202, 2)
        for buy in range(30, 46, 5)
        for sell in range(55, 76, 5)
    ),
    "ema_pullback_reclaim": tuple(
        (trend, entry, n, most)
        for trend in range(5, 202, 4)
        for entry in range(5, trend, 4)
        for n in range(7, 22, 7)
        for most in range(55, 76, 5)
    ),
    "rsi_momentum_ema": tuple(
        (trend, leave, n, buy, sell)
        for trend in range(5, 202, 8)
        for leave in range(5, trend, 8)
        for n in range(7, 22, 7)
        for buy in range(45, 61, 5)
        for sell in range(65, 86, 5)
    ),
}
#: every other grid module of the fast engine, and why the cell does not import it (RB-956)
ELSEWHERE = {
    "grid_adx": "Wilder's ADX filter on whole arrays, no family: nothing calls it yet.",
    "grid_adx_search": "The command searching one family under his ADX filter, through the cell.",
    "grid_combo": "Joins three to five families into one strategy: a helper, no family.",
    "grid_combo_search": "The command for his combination search over the families' settings.",
    "grid_daily_rule": "Shows a daily rule to hourly bars: a helper, no family.",
    "grid_finds": "Says which setting of a search is a find: a judge, no family.",
    "grid_judge": "Judges the search's kept results: no family.",
    "grid_mtf": "His pairing reads days and hours, the cell one series: see grid_mtf_search.",
    "grid_mtf_search": "The command that searches his forty-two hourly pairs on one line.",
    "grid_orb": "The opening range needs each bar's day and minute: searched by grid_orb_search.",
    "grid_orb_search": "The command that searches his opening-range breakout on one line.",
    "grid_queue": "Keeps the ladder's waiting list of the search's finds: no family.",
    "grid_search": "This search itself, which asks the cell for each family.",
    "grid_walk": "Walks his lines through the pairs, the combinations and the opening range.",
}
STAKE = int(command.CAPITAL * 100)  #: the pence each leg trades, so the table's floor is met
LEG = judge_book.Costs().of(STAKE) / STAKE  #: a leg's every cost, a part of what it trades
TOGETHER = 200  #: settings whose averages are worked out together

Floats = NDArray[np.float64]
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


def trades_of(decided: list[tuple[int, int | None]], opens: Sequence[Decimal]) -> tuple[Trade, ...]:
    """Each trade at the open after its deciding bar; one decided on the last bar is not made."""
    last, out = len(opens) - 1, []
    for b, s in decided:
        if b < last:
            sold = None if s is None or s == last else s + 1
            out.append((b + 1, sold, opens[b + 1], None if sold is None else opens[sold]))
    return tuple(out)


Priced = Bar | Timed  #: a daily bar or one of a shorter span, the hour


def day_of(bar: Priced) -> date:
    """The day a bar is of: a daily bar's own, an hour's the day it starts in UTC."""
    return bar.day if isinstance(bar, Bar) else bar.start.date()


def daily_gains(trades: Sequence[Trade], bars: Sequence[Priced]) -> Floats:
    """Each bar's gain after costs: a held day marked at its close, a trade's legs paying `LEG`."""
    opens, closes = (np.array([float(getattr(b, k)) for b in bars]) for k in ("open", "close"))
    return marked(trades, opens, closes)


def marked(trades: Sequence[Trade], opens: Floats, closes: Floats) -> Floats:
    """`daily_gains` on prices already read into arrays."""
    grows = np.ones(len(opens))
    for bought, sold, _, _ in trades:
        if sold is not None:
            grows[bought] = (1 - LEG) * closes[bought] / opens[bought]
            grows[bought + 1 : sold] = closes[bought + 1 : sold] / closes[bought : sold - 1]
            grows[sold] = (1 - LEG) * opens[sold] / closes[sold - 1]
    return grows - 1


def row(setting: tuple[int, ...], stop: str, decided: cell.Decided, bars: Sequence[Priced]) -> Row:
    """The row of one setting's trades under one stop, its bars marked at each close, its year
    the days the bars cover, its Sharpe's year the bars those days make."""
    if isinstance(decided, str):
        return Row(setting, stop, (), None, None, None, None, decided)
    trades = trades_of(decided, [bar.open for bar in bars])
    days = daily_gains(trades, bars)
    grows = days + 1
    worth = np.cumprod(grows)
    gain = float(worth[-1]) - 1
    spread = float(days.std())
    covered = len({day_of(bar) for bar in bars})
    return Row(
        setting,
        stop,
        trades,
        gain,
        (1 + gain) ** (YEAR / covered) - 1,
        float((1 - worth / np.maximum.accumulate(np.r_[1.0, worth])[1:]).max()),
        float(days.mean()) / spread * (YEAR * len(bars) / covered) ** 0.5 if spread > 0 else None,
    )


def _rows(family: str, bars: Sequence[Priced], settings: Sequence[tuple[int, ...]]) -> list[Row]:
    """Each setting's rows, a stop each, in the order of his stops."""
    return [
        row(tuple(setting), stop.value, decided, bars)
        for setting, stops in zip(settings, cell.family(family, bars, settings), strict=True)
        for stop, decided in stops.items()
    ]


def whole_lines(file: Path) -> Iterator[str]:
    """A kept file's lines that were written to their end: one cut short is not given."""
    with file.open(encoding="utf-8", newline="\n") as lines:
        yield from (line for line in lines if line.endswith("\n"))


def _read(file: Path, key: str) -> list[Row]:
    """The rows the file holds; one written for other bars or another family is refused."""
    first = json.dumps(key) + "\n"
    if not file.is_file() or (
        file.stat().st_size < len(first)
        and first.startswith(file.read_text(encoding="utf-8"))  # bounded: under a line
    ):
        file.write_text(first, encoding="utf-8")
    lines = whole_lines(file)
    if (head := next(lines, None)) is None or json.loads(head) != key:
        raise ValueError(f"{file}: not written for {key}: carry on refused")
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


def refuse_sealed(bars: Sequence[Priced]) -> None:
    """A bar of the sealed last year is refused, naming its day."""
    if sealed := [day_of(bar) for bar in bars if day_of(bar) > history_bars.SEALED_TO]:
        raise ValueError(
            f"{sealed[0]}: inside the sealed last year, after {history_bars.SEALED_TO}"
        )


def search(
    family: str,
    bars: Sequence[Priced],
    settings: Sequence[tuple[int, ...]],
    file: Path,
    most: int | None = None,
) -> Searched:
    """Try each setting the file lacks, `most` of them at the most, keeping each one's rows in the
    file as it ends; give back every row the file holds. It says how many settings a second."""
    refuse_sealed(bars)
    key = f"{family} {hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}"
    done = {row.setting for row in _read(file, key)}
    left = [s for s in settings if tuple(s) not in done][:most]
    if left:  # only a writer cuts: another's line may still be being written
        with file.open("rb") as kept:
            end = sum(len(line) for line in kept if line.endswith(b"\n"))
        os.truncate(file, end)
    started = timer.monotonic()
    for at in range(0, len(left), TOGETHER):
        made = _rows(family, bars, left[at : at + TOGETHER])
        with file.open("a", encoding="utf-8") as out:
            out.writelines(
                _line(made[n : n + len(STOP_BLOCKS)]) for n in range(0, len(made), len(STOP_BLOCKS))
            )
    rate = len(left) / max(timer.monotonic() - started, 1e-9)
    sys.stdout.write(f"{family}: {len(left)} settings tried, {rate:,.1f} settings a second\n")
    rows = tuple(_read(file, key))
    return Searched(rows, len(rows))


def find(name: str) -> Line:
    """The line a typed name means: any case, `.L` for London, else New York's first."""
    base = name.upper()
    london = base.endswith(".L")
    base = base.removesuffix(".L")
    sets: list[Sequence[Line]] = [universe.SP500, universe.NASDAQ100, universe.MIDCAP400]
    sets += [universe.SMALLCAP600, universe.RUSSELL, universe.FTSE350, universe.ETFS]
    sets += [universe.BROADS, universe.UNIVERSE, universe.WATCHLIST, STUDIED, LINES]
    every = [each for one in sets for each in one]
    kinds = ("LSE",) if london else ("US", "LSE")
    for venue in kinds:
        for each in every:
            if each.symbol == base and each.venue == venue:
                return each
    raise ValueError(f"{name}: no line of that name is held, watched or on the research list")


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_search ema_cross VUSA`: the family's whole range over the line's
    sealed daily bars, its file in the data folder, carried on where it was stopped; `... VUSA 1h`
    over its hours, none the store is asked for after `SEALED_TO`, in a file named with the span."""
    family, symbol, *span = argv
    if family not in WHOLE_RANGES:
        raise ValueError(f"{family}: {ELSEWHERE.get(family, 'no family of that name')}")
    home = Path(env["KESTREL2_DATA"])
    line = find(symbol)
    path = history_bars.database(home)
    sealed = datetime.combine(history_bars.SEALED_TO + timedelta(1), time(), UTC)
    bars: Sequence[Priced] = (
        store.timed(path, line, span[0], EPOCH, sealed)
        if span
        else history_bars.Daily(path, sealed=True)(line)
    )
    file = home / "grid_search" / ("-".join((family, line.venue, line.symbol, *span)) + ".jsonl")
    file.parent.mkdir(exist_ok=True)
    found = search(family, bars, WHOLE_RANGES[family], file)
    sys.stdout.write(
        f"{found.tried} rows of {len(WHOLE_RANGES[family]) * len(STOP_BLOCKS)} in {file}\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
