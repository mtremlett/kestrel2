"""balanced_replay - THE PLAIN FOUR-ASSET HOLDING REPLAYED ON ITS OWN HISTORY (RB-1010), a command
run by hand: `python -m lab.balanced_replay <data folder>`. The four lines, re-set at each month
end by part 1's own rule (`desk.balanced`) under the desk's open-risk cap and its 10% stops, nothing
else held, each trade charged the judge's one cost table for its line. The yearly swing, counted
from the first day held, is kept twice: of the money in the four lines (the figure set beside
paper, which holds less while other lines are held) and of the whole capital. It reads the
history with its last year sealed; a line with no dividends-in history is named. The answer is
kept once with the day it was made: a later run never writes over it, and says whether it agrees.
No rung, no mark, never an edge."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk.balanced import equal_risk_shares
from desk.command import CAPITAL
from desk.lines import TAG, TRADED, Line
from desk.orders import Settings
from desk.orders_stop import stop_under
from desk.risk import TRADING_DAYS_A_YEAR, volatility
from desk.store import Bar
from lab import history_bars, rung
from lab.judge_book import Costs, table
from lab.rung import Rates

HOLDING_FOUR = ("VUAG", "SGLN", "CMOD", "IDTL")  #: the holding he said yes to on 27 Dec
REPLAY_FILE = Path("judge") / "balanced_replay.json"  #: under the data folder, written once
CAP = Settings(capital=CAPITAL).open_risk  #: the desk's own open-risk cap, never a second copy
Door = Callable[[Line], Sequence[Bar]]
Prices = dict[str, dict[date, Decimal]]


def _history(door: Door, line: Line) -> tuple[Sequence[Bar], bool]:
    """The line's dividends-in twin, or, the store lacking it, its prices as traded (False)."""
    try:
        return door(replace(line, symbol=line.symbol + TAG, adjusted=True)), True
    except ValueError:
        return door(line), False


def _aim(lines: Mapping[str, Line], price: Prices, day: date, equity: Decimal) -> dict[str, int]:
    """Part 1's shares at the month end `day`, sized on the equity; none while a line is short."""
    closes = {s: sorted((d, p) for d, p in price[s].items() if d <= day) for s in lines}
    stops = {s: stop_under(line, price[s][day]) for s, line in lines.items()}
    on = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
    return dict(equal_risk_shares(closes, stops, {}, equity, CAP, on).shares)


def replay(
    lines: Mapping[str, Line], bars: Mapping[str, Sequence[Bar]], rates: Rates
) -> tuple[list[float], list[float], Decimal, tuple[date, date]]:
    """Daily returns of the money in the lines and of the whole capital, from the day after the
    first held, the pounds paid in costs, and the first day held and the last replayed. Days every
    line traded alone; a dollar line's day with no rate is refused by name."""
    days = sorted(set.intersection(*({b.day for b in bars[s]} for s in lines)))
    price = {
        s: {b.day: b.close * rung.rate(line, rates, b.day) for b in bars[s] if b.day in days}
        for s, line in lines.items()
    }
    shares, cash, costs = dict.fromkeys(lines, 0), CAPITAL, Decimal(0)
    invested, capital, first = list[float](), list[float](), None
    for n, day in enumerate(days):
        before = sum((shares[s] * price[s][days[n - 1]] for s in lines), Decimal(0)) if n else 0
        worth, equity = sum((shares[s] * price[s][day] for s in lines), Decimal(0)), cash + before
        paid = Decimal(0)
        if n + 1 < len(days) and days[n + 1].month != day.month:
            for s, held in _aim(lines, price, day, cash + worth).items():
                traded = abs(held - shares[s]) * price[s][day]
                fee = Decimal(Costs(*table(lines[s])).of(round(traded * 100)) if traded else 0)
                cash -= (held - shares[s]) * price[s][day] + fee / 100
                paid, shares[s] = paid + fee / 100, held
        if before:
            invested.append(float((worth - paid) / before - 1))
            after = cash + sum((shares[s] * price[s][day] for s in lines), Decimal(0))
            capital.append(float(after / equity - 1))
        if first is None and any(shares.values()):
            first = day
        costs += paid
    if first is None:
        raise ValueError(f"{', '.join(lines)}: no month end with a year of closes; nothing held")
    return invested, capital, costs, (first, days[-1])


def _swing(returns: list[float]) -> float:
    return round(float(volatility(tuple(returns)) * Decimal(TRADING_DAYS_A_YEAR).sqrt()), 6)


def main(argv: Sequence[str], door: Door | None = None, rates: Rates | None = None) -> int:
    """Replays the four on the sealed history and keeps the answer once; 1 when a kept answer
    differs from this run's, which is told and never written over."""
    home = Path(argv[0])
    door = door or history_bars.Daily(history_bars.database(home), sealed=True).traded
    rates = history_bars.pounds(home) if rates is None else rates
    lines = {line.symbol: line for line in TRADED if line.symbol in HOLDING_FOUR}
    read = {s: _history(door, line) for s, line in lines.items()}
    missing = [s for s in HOLDING_FOUR if not read[s][1]]
    for s in missing:
        sys.stdout.write(f"{s}: no history with its dividends in; replayed on its traded prices\n")
    bars = {s: r[0] for s, r in read.items()}
    invested, capital, costs, (first, last) = replay(lines, bars, rates)
    answer = {
        "yearly_swing_of_invested": _swing(invested),
        "yearly_swing_of_capital": _swing(capital),
        "costs_pounds": float(round(costs, 2)),
        "dividends_missing": missing,
        "first": first.isoformat(),
        "last": last.isoformat(),
        "made": date.today().isoformat(),
    }
    sys.stdout.write(", ".join(f"{k} {v}" for k, v in answer.items()) + "\n")
    path = home / REPLAY_FILE
    if path.exists():
        was = json.loads(path.read_text(encoding="utf-8"))  # bounded: one answer, written once
        same = {k: v for k, v in was.items() if k != "made"} == {
            k: v for k, v in answer.items() if k != "made"
        }
        told = "agrees" if same else "differs, and is not kept"
        sys.stdout.write(f"{path}: kept on {was['made']}, never written over; this run {told}\n")
        return 0 if same else 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(answer, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    sys.stdout.write(f"{path}: kept\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] or [os.environ["KESTREL2_DATA"]]))
