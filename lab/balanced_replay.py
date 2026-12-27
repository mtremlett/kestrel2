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
from typing import NamedTuple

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


def _aim(price: Prices, stops: dict[str, Decimal], day: date, equity: Decimal) -> dict[str, int]:
    """Part 1's shares at the month end `day`, in pounds, sized on the equity under each line's
    stop that day; none while a line is short."""
    closes = {s: sorted((d, p) for d, p in price[s].items() if d <= day) for s in stops}
    on = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
    return dict(equal_risk_shares(closes, stops, {}, equity, CAP, on).shares)


def _fee(line: Line, traded: Decimal) -> Decimal:
    """The judge's one cost table for the line, in pounds, on a trade of `traded` pounds."""
    return Decimal(Costs(*table(line)).of(round(traded * 100))) / 100 if traded else Decimal(0)


class Run(NamedTuple):
    """The replay's daily returns of the money in the lines and of the whole capital, from the
    day after the first held; the pounds paid in costs; each line sold at its stop, by day; the
    first day held and the last replayed."""

    invested: list[float]
    capital: list[float]
    costs: Decimal
    stopped: list[tuple[str, str]]
    span: tuple[date, date]


def replay(lines: Mapping[str, Line], bars: Mapping[str, Sequence[Bar]], rates: Rates) -> Run:
    """The holding over the days every line traded, re-set at each month-end close, each line
    bought carrying the desk's stop under that close, on its own price as the desk's order
    rests: a day whose low reaches it sells there, at the open when it opened under, valued in
    pounds at that day's rate, and the money waits as cash for the next month end. A dollar
    line's day with no rate is refused by name."""
    days = sorted(set.intersection(*({b.day for b in bars[s]} for s in lines)))
    rate = {s: {d: rung.rate(line, rates, d) for d in days} for s, line in lines.items()}
    bar = {s: {b.day: b for b in bars[s] if b.day in rate[s]} for s in lines}
    price = {s: {d: b.close * rate[s][d] for d, b in bar[s].items()} for s in lines}
    shares, stop, cash = dict.fromkeys(lines, 0), dict.fromkeys(lines, Decimal(0)), CAPITAL
    run, first = Run([], [], Decimal(0), [], (days[0], days[-1])), None
    for n, day in enumerate(days):
        before = sum((shares[s] * price[s][days[n - 1]] for s in lines), Decimal(0)) if n else 0
        equity, sold, paid = cash + before, Decimal(0), Decimal(0)
        for s in [s for s in lines if shares[s] and bar[s][day].low <= stop[s]]:
            out = shares[s] * min(stop[s], bar[s][day].open) * rate[s][day]
            sold, paid, shares[s] = sold + out, paid + _fee(lines[s], out), 0
            run.stopped.append((s, day.isoformat()))
        cash += sold - paid
        worth = sum((shares[s] * price[s][day] for s in lines), Decimal(0))
        if n + 1 < len(days) and days[n + 1].month != day.month:
            stop = {s: stop_under(line, bar[s][day].close) for s, line in lines.items()}
            pounds = {s: stop[s] * rate[s][day] for s in lines}
            for s, held in _aim(price, pounds, day, cash + worth).items():
                fee = _fee(lines[s], abs(held - shares[s]) * price[s][day])
                cash -= (held - shares[s]) * price[s][day] + fee
                paid, shares[s] = paid + fee, held
        if before:
            run.invested.append(float((worth + sold - paid) / before - 1))
            after = cash + sum((shares[s] * price[s][day] for s in lines), Decimal(0))
            run.capital.append(float(after / equity - 1))
        first = first or (day if any(shares.values()) else None)
        run = run._replace(costs=run.costs + paid)
    if first is None:
        raise ValueError(f"{', '.join(lines)}: no month end with a year of closes; nothing held")
    return run._replace(span=(first, days[-1]))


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
    run = replay(lines, bars, rates)
    (first, last), costs = run.span, run.costs
    answer = {
        "yearly_swing_of_invested": _swing(run.invested),
        "yearly_swing_of_capital": _swing(run.capital),
        "costs_pounds": float(round(costs, 2)),
        "dividends_missing": missing,
        "stopped": [list(each) for each in run.stopped],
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
