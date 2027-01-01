"""balanced_replay - THE PLAIN FOUR-ASSET HOLDING REPLAYED ON ITS OWN HISTORY (RB-1010), a command
run by hand: `python -m lab.balanced_replay <data folder>`. The four lines, re-set at each month
end to what paper buys (`desk.balanced`): the pot less the cash kept and the zoo's allowance, shared
one over each line's swing, nothing else held. Stops move as paper's: 10% under the newest buy, then
up only, with the trail and the gain's lock (`desk.restop`). Each trade is charged the judge's one
cost table for its line. The yearly swing, counted
from the first day held, is kept twice: of the money in the four lines (the figure set beside
paper, which holds less while other lines are held) and of the whole capital. It reads the
history with its last year sealed; a line that pays out (the research list's LONDON_ADJUSTED) with
no dividends-in history refuses the replay by name, and one that pays nothing is named. The
answer is kept once with the day it was made: a later run never writes over it, and says whether
it agrees.
The whole pot's gain of each session since the first held is kept beside it, once, by day.
Asked for twice the costs (`<data folder> 2`), every trade is charged the table doubled and only
those days are kept, in a file of their own that says so (RB-1156).
Asked for `<data folder> paper`, it replays nothing and keeps nothing: each line's shares paper
first bought are told beside this replay's own aim for the month end before (RB-1234).
No rung, no mark, never an edge."""

from __future__ import annotations

import json
import os
import sys
from bisect import bisect_right
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

from desk import book, keeper
from desk.balanced import BALANCED_LINES, BALANCED_WORD, KEPT_CASH, RESET_BAND, _month_end, weighed
from desk.balanced import _swing as line_swing
from desk.command import CAPITAL, ROOT
from desk.lines import TAG, TRADED, Line
from desk.orders import ZOO_ROOM, strategy_of
from desk.orders_stop import stop_under
from desk.restop import chandelier, locked
from desk.risk import TRADING_DAYS_A_YEAR, volatility
from desk.store import Bar
from lab import history_bars, rung, universe
from lab.judge_book import Costs, table
from lab.rung import Rates

HOLDING_FOUR = ("VUAG", "SGLN", "CMOD", "IDTL")  #: the holding he said yes to on 27 Dec
REPLAY_FILE = Path("judge") / "balanced_replay.json"  #: under the data folder, written once
DAYS_FILE = Path("judge") / "balanced_replay_days.json"  #: the pot's gain by day, written once
TWICE_FILE = Path("judge") / "balanced_replay_days_twice.json"  #: the same at twice the costs
Door = Callable[[Line], Sequence[Bar]]
Prices = dict[str, dict[date, Decimal]]


def _history(door: Door, line: Line) -> tuple[Sequence[Bar], bool]:
    """The line's dividends-in twin, or, the store lacking it, its prices as traded (False)."""
    try:
        return door(replace(line, symbol=line.symbol + TAG, adjusted=True)), True
    except ValueError:
        return door(line), False


def _unread_payers(read: Mapping[str, tuple[Sequence[Bar], bool]]) -> None:
    """Raises, naming each line that pays out (the research list, read now) with no dividends-in
    history: nothing is replayed or kept. A line that pays nothing passes here."""
    payers = {ln.symbol.removesuffix(TAG) for ln in universe.LONDON_ADJUSTED}
    refused = [s for s in HOLDING_FOUR if s in payers and not read[s][1]]
    if refused:
        raise ValueError(
            f"{', '.join(refused)}: no history with its dividends in, and they pay out; "
            "nothing is replayed or kept"
        )


def _aim(price: Prices, day: date, equity: Decimal) -> dict[str, int]:
    """Paper's full sizing at the month end `day`, in pounds, nothing else held: the equity less
    the cash kept and the zoo's allowance, weighed one over each swing; none while one is short."""
    closes = {s: sorted((d, p) for d, p in price[s].items() if d <= day) for s in price}
    if any(len(c) <= TRADING_DAYS_A_YEAR for c in closes.values()):
        return {}
    free = max(equity * (1 - KEPT_CASH) - ZOO_ROOM.capital, Decimal(0))
    aim = weighed(free, {s: line_swing(s, c, day) for s, c in closes.items()})
    return {s: int(aim[s] / c[-1][1]) for s, c in closes.items()}


class Buy(NamedTuple):
    """A line's newest buy, in its own money, and the stop resting under it."""

    at: Decimal
    entry: date
    stop: Decimal


def _raised(line: Line, seen: Sequence[Bar], buy: Buy) -> Buy:
    """Paper's stop after the day's close, the newest of `seen`: up to the trail or the gain's
    lock where either is higher, never down."""
    if seen[-1].day <= buy.entry:
        return buy
    ups = (chandelier(line, seen, buy.entry), locked(buy.at, seen[-1].close))
    return buy._replace(stop=max([buy.stop, *(x for x in ups if x is not None)]))


def _fee(line: Line, traded: Decimal, times: int) -> Decimal:
    """The judge's one cost table for the line, doubled when `times` is 2, in pounds, on a trade
    of `traded` pounds."""
    costs = Costs(*table(line))
    costs = costs.twice() if times == 2 else costs
    return Decimal(costs.of(round(traded * 100))) / 100 if traded else Decimal(0)


class Run(NamedTuple):
    """The replay's daily returns of the money in the lines and of the whole capital, from the
    day after the first held; the pounds paid in costs; each line sold at its stop, by day; the
    first day held and the last replayed; the whole capital's return of every session, by day."""

    invested: list[float]
    capital: list[float]
    costs: Decimal
    stopped: list[tuple[str, str]]
    span: tuple[date, date]
    gains: dict[str, float]


def _note(run: Run, since: date | None, invested: Decimal | None, gain: Decimal) -> None:
    """One session's returns. `invested` is None when the lines held nothing into it, and the
    swings leave it out; its gain is kept by day all the same from the day after the first held
    (`since` None until then), one wholly in cash too."""
    if invested is not None:
        run.invested.append(float(invested))
        run.capital.append(float(gain))
    if since:
        run.gains[since.isoformat()] = float(gain)


def replay(
    lines: Mapping[str, Line], bars: Mapping[str, Sequence[Bar]], rates: Rates, times: int = 1
) -> Run:
    """The holding over the days every line traded, re-set at each month-end close, each buy
    carrying the desk's stop under that close, on its own price as the desk's order rests,
    moved up as paper moves it: a day whose low reaches it sells there, at the open when it
    opened under, valued in pounds at that day's rate, and the money waits as cash for the next
    month end. A dollar line's day with no rate is refused by name."""
    days = sorted(set.intersection(*({b.day for b in bars[s]} for s in lines)))
    rate = {s: {d: rung.rate(line, rates, d) for d in days} for s, line in lines.items()}
    bar = {s: {b.day: b for b in bars[s] if b.day in rate[s]} for s in lines}
    price = {s: {d: b.close * rate[s][d] for d, b in bar[s].items()} for s in lines}
    shares, buys, cash = dict.fromkeys(lines, 0), dict[str, Buy](), CAPITAL
    own = {s: sorted(bars[s], key=lambda b: b.day) for s in lines}
    on = {s: [b.day for b in own[s]] for s in lines}
    run = Run([], [], Decimal(0), [], (days[0], days[-1]), {})
    first: date | None = None
    for n, day in enumerate(days):
        before = sum((shares[s] * price[s][days[n - 1]] for s in lines), Decimal(0)) if n else 0
        equity, sold, paid = cash + before, Decimal(0), Decimal(0)
        for s in [s for s in lines if shares[s] and bar[s][day].low <= buys[s].stop]:
            out = shares[s] * min(buys[s].stop, bar[s][day].open) * rate[s][day]
            sold, paid, shares[s] = sold + out, paid + _fee(lines[s], out, times), 0
            run.stopped.append((s, day.isoformat()))
        cash += sold - paid
        worth = sum((shares[s] * price[s][day] for s in lines), Decimal(0))
        if n + 1 < len(days) and days[n + 1].month != day.month:
            for s, held in _aim(price, day, cash + worth).items():
                if held > shares[s]:  #: a new buy: paper's stop rests afresh under it
                    close = bar[s][day].close
                    buys[s] = Buy(close, day, stop_under(lines[s], close))
                fee = _fee(lines[s], abs(held - shares[s]) * price[s][day], times)
                cash -= (held - shares[s]) * price[s][day] + fee
                paid, shares[s] = paid + fee, held
        seen = {s: own[s][: bisect_right(on[s], day)] for s in lines if shares[s]}
        buys.update({s: _raised(lines[s], to, buys[s]) for s, to in seen.items()})
        after = cash + sum((shares[s] * price[s][day] for s in lines), Decimal(0))
        lines_gain = (worth + sold - paid) / before - 1 if before else None
        _note(run, day if first else None, lines_gain, after / equity - 1)
        first = first or (day if any(shares.values()) else None)
        run = run._replace(costs=run.costs + paid)
    if first is None:
        raise ValueError(f"{', '.join(lines)}: no month end with a year of closes; nothing held")
    return run._replace(span=(first, days[-1]))


def _swing(returns: list[float]) -> float:
    return round(float(volatility(tuple(returns)) * Decimal(TRADING_DAYS_A_YEAR).sqrt()), 6)


def _keep_days(path: Path, days: Mapping[str, object]) -> int:
    """Keeps the days once; 1 when the kept ones differ from this run's, which is told."""
    text = json.dumps(days, indent=2) + "\n"
    if not path.exists():
        path.write_text(text, encoding="utf-8")
        sys.stdout.write(f"{path}: kept\n")
    elif path.read_text(encoding="utf-8") != text:  # bounded: one run's days, written once
        sys.stdout.write(f"{path}: never written over; this run's days differ, and are not kept\n")
        return 1
    return 0


def _keep_twice(home: Path, run: Run) -> int:
    """Keeps the days at twice the costs, only over the same days as those kept at true costs."""
    true = home / DAYS_FILE
    was = true.read_text(encoding="utf-8") if true.exists() else "{}"  # bounded: one run's days
    if list(json.loads(was)) != list(run.gains):
        sys.stdout.write(f"{true}: not these days at true costs; none kept at twice\n")
        return 1
    kept = {"times_true_costs": 2, "costs_pounds": float(round(run.costs, 2)), "gains": run.gains}
    return _keep_days(home / TWICE_FILE, kept)


def _beside_paper(home: Path) -> int:
    """Each line's shares bought on the first day paper bought it, told beside the replay's aim for
    the month end before, on the desk's kept bars and that day's kept rate; 1 when a line is
    further off than the re-set's band. A line not bought while others were is none held since the
    holding's first buy. No desk's folder, or a line short of closes, is refused, never passed."""
    root = home / ROOT
    if not root.is_dir():
        raise ValueError(f"{root}: no desk's folder, so paper's buys cannot be read")
    ours = (f for f in book.fills(root) if strategy_of(f.order_id) == BALANCED_WORD)
    buys = [f for f in ours if f.quantity > 0]
    if not buys:
        sys.stdout.write("no buy of the holding is on the desk's ledger: nothing to compare\n")
        return 0
    start, off, all_ = min(f.day for f in buys), list[str](), len(BALANCED_LINES)
    saved, _ = keeper.saved(home, max(f.day for f in buys), BALANCED_LINES)
    for s in (line.symbol for line in BALANCED_LINES):
        day = min((f.day for f in buys if f.symbol == s), default=start)
        paper = sum(f.quantity for f in buys if f.symbol == s and f.day == day)
        end, price = _month_end(day), Prices()
        for line in BALANCED_LINES:
            rate = book.rate(root, line.currency, day)
            price[line.symbol] = {b.day: b.close * rate for b in saved[line] if b.day <= end}
        aim = _aim(price, end, CAPITAL)
        if not aim:
            raise ValueError(f"{s} {day}: a line has under a year of closes to {end}, so no aim")
        gap = abs(paper - aim[s]) * price[s][max(price[s])]
        off += [s] if gap > RESET_BAND * CAPITAL else []
        told = f"paper {paper}, replay {aim[s]} for {end}, {gap:.0f} pounds apart"
        sys.stdout.write(f"{s} {day}: {told}\n")
    named = f"; off: {', '.join(off)}" if off else ""
    sys.stdout.write(f"{all_ - len(off)} of {all_} lines agree{named}\n")
    return 1 if off else 0


def main(argv: Sequence[str], door: Door | None = None, rates: Rates | None = None) -> int:
    """Replays the four on the sealed history and keeps the answer once; 1 when a kept answer
    differs from this run's, which is told and never written over. A second word of 2 keeps the
    days at twice the costs instead; paper sets the aims beside paper's buys (_beside_paper)."""
    asked = list(argv[1:]) or ["1"]
    if asked == ["paper"]:
        return _beside_paper(Path(argv[0]))
    if asked not in (["1"], ["2"]):
        raise ValueError(f"costs are charged once (1) or twice (2), not {' '.join(asked)}")
    times = int(asked[0])
    home = Path(argv[0])
    door = door or history_bars.Daily(history_bars.database(home), sealed=True).traded
    rates = history_bars.pounds(home) if rates is None else rates
    lines = {line.symbol: line for line in TRADED if line.symbol in HOLDING_FOUR}
    read = {s: _history(door, line) for s, line in lines.items()}
    _unread_payers(read)
    missing = [s for s in HOLDING_FOUR if not read[s][1]]
    for s in missing:
        sys.stdout.write(f"{s}: no history with its dividends in; replayed on its traded prices\n")
    bars = {s: r[0] for s, r in read.items()}
    run = replay(lines, bars, rates, times)
    if times == 2:
        return _keep_twice(home, run)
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
        return _keep_days(home / DAYS_FILE, run.gains) if same else 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(answer, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    sys.stdout.write(f"{path}: kept\n")
    return _keep_days(home / DAYS_FILE, run.gains)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] or [os.environ["KESTREL2_DATA"]]))
