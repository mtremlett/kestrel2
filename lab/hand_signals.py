"""hand_signals - HIS HAND SIGNALS, READ ONLY (Phase 6; his Thu 3 Dec): for each line he watches
(`universe.WATCHLIST`, the one list of his lines) and each of four trend rules, the events of the
newest finished daily bar, each told him once by Telegram through `messenger.send`.

BUY: entry the close, the first stop entry less 2 x ATR(20), R the entry less that stop, and TP1,
TP2, TP3 at 1R, 2R and 3R. While the trade is open the stop is a chandelier trail: the highest
high since entry less 3 x ATR(22), never moved down; it starts from the entry close, so the
highest high is never lower than the entry. TP1-3 are said on the bar whose high first
reaches each, STOP on the bar whose low reaches the trail, SELL when the rule itself exits.
A BUY whose stop would be at or under nothing (a 3x line after a crash) is refused, named in the
round's words, and never stops the other lines or rules (pattern 20).
It places nothing: it imports no broker, order, book or placing module. No rule here has passed
the ladder, so every word ends by saying so (B6)."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, localcontext
from enum import Enum
from pathlib import Path
from typing import NamedTuple

from desk import bars, messenger, venues
from desk.lines import Line
from desk.store import Bar
from desk.strategy import ARITHMETIC, STRATEGIES, WIRING, Action, _run
from lab import history_bars, stop_rules, universe

#: his three trend rules, and the desk's 9/21 exponential cross (WIRING; his 3 Dec ask)
TREND_RULES = ("supertrend_10_3", "breakout_20_10", "trend_50_200", "ema_9_21")
STOP_ATRS = 2  #: the first stop: entry less this many ATR(stop_rules.WINDOW)
TRAIL_ATRS, TRAIL_WINDOW = 3, 22  #: the chandelier: highest high less 3 x ATR(22)
TIMEFRAME = "daily"
UNJUDGED = "machinery, unjudged: not advice"


class Event(Enum):
    """What a bar says of one rule's trade on one line."""

    BUY = "BUY"
    TP1 = "TP1"
    TP2 = "TP2"
    TP3 = "TP3"
    STOP = "STOP"
    SELL = "SELL"


TARGETS = (Event.TP1, Event.TP2, Event.TP3)


class Unlevelled(ValueError):
    """A BUY whose first stop is not between nothing and its entry: no trade to level."""


@dataclass(frozen=True)
class Levels:
    """A trade's entry and first stop, fixed at its BUY; the targets are R multiples of them."""

    entry: Decimal
    stop: Decimal

    def __post_init__(self) -> None:
        if not 0 < self.stop < self.entry:
            raise Unlevelled(f"a stop of {self.stop} is not under the entry {self.entry}")

    @property
    def targets(self) -> tuple[Decimal, Decimal, Decimal]:
        """TP1, TP2, TP3: the entry plus 1R, 2R and 3R."""
        r = self.entry - self.stop
        return self.entry + r, self.entry + 2 * r, self.entry + 3 * r


@dataclass(frozen=True)
class Signal:
    """One event of one rule's trade on one line, on the bar of `day`."""

    line: Line
    rule: str
    bought: date  #: the trade's BUY bar
    event: Event
    day: date
    levels: Levels
    trail: Decimal  #: the stop in force after this bar

    @property
    def name(self) -> str:
        """Its name on the delivery record: one message per line, rule, trade and event."""
        return f"hand {self.line.symbol} {self.rule} {self.bought} {self.event.value}"

    @property
    def words(self) -> str:
        """What he reads: the line, rule, timeframe and every level, then that it is unjudged."""
        line, (tp1, tp2, tp3) = self.line, map(_price, self.levels.targets)
        lever = f"{line.leverage}x leveraged, " if line.leverage > 1 else ""
        return (
            f"{self.event.value} {line.symbol} ({lever}{line.venue}, {line.currency}) by "
            f"{self.rule}, {TIMEFRAME} bar of {self.day}; bought {self.bought}\n"
            f"entry {_price(self.levels.entry)}  stop {_price(self.levels.stop)}  "
            f"trail {_price(self.trail)}\nTP1 {tp1}  TP2 {tp2}  TP3 {tp3}\n{UNJUDGED}"
        )


@dataclass(frozen=True)
class Refused:
    """A rule's BUY on the bar of `day` that could not be levelled, and why."""

    rule: str
    day: date
    why: str


class Found(NamedTuple):
    """What a line's bars say: the events, and the BUYs refused for want of a stop."""

    signals: tuple[Signal, ...]
    refused: tuple[Refused, ...]


def _price(amount: Decimal) -> str:
    """A level as he would type it: to the penny, or to four places under 10."""
    return str(amount.quantize(Decimal("0.01") if amount >= 10 else Decimal("0.0001")))


def _trade(
    line: Line, rule: str, series: Sequence[Bar], start: int, actions: Sequence[Action]
) -> Iterator[Signal]:
    """One trade from its BUY at series[start]: its events until its STOP or the rule's SELL.
    The bar's low is judged against the trail before the bar; the trail then takes its high."""
    bought = series[start]
    levels = Levels(
        bought.close,
        bought.close - STOP_ATRS * stop_rules.atr(series[start - stop_rules.WINDOW : start + 1]),
    )
    top, trail, reached = bought.close, levels.stop, 0
    yield Signal(line, rule, bought.day, Event.BUY, bought.day, levels, trail)
    for n in range(start + 1, len(series)):
        bar, held = series[n], trail
        stopped = bar.low <= held
        if not stopped:
            top = max(top, bar.high)
            near = series[n - TRAIL_WINDOW : n + 1]
            trail = max(trail, top - TRAIL_ATRS * stop_rules.atr(near, TRAIL_WINDOW))
        while reached < len(TARGETS) and bar.high >= levels.targets[reached]:
            yield Signal(line, rule, bought.day, TARGETS[reached], bar.day, levels, trail)
            reached += 1
        if stopped or actions[n] is Action.SELL:
            event = Event.STOP if stopped else Event.SELL
            yield Signal(line, rule, bought.day, event, bar.day, levels, trail)
            return


def signals(line: Line, series: Sequence[Bar]) -> Found:
    """Every event of each rule's trades over a line's daily bars, oldest first. A BUY before
    the history holds an ATR(22) is no trade here: its trail could not be set. One whose stop
    is not above nothing is refused, by rule and day; the rest go on."""
    with localcontext(ARITHMETIC):
        made = {**STRATEGIES, **WIRING}
        found: list[Signal] = []
        refused: list[Refused] = []
        for rule in TREND_RULES:
            actions = [d.action for d in _run(rule, made[rule](), line.symbol, series)]
            for start, action in enumerate(actions):
                if action is Action.BUY and start >= TRAIL_WINDOW:
                    try:  #: Levels is made before the BUY is yielded: nothing half-said
                        found.extend(_trade(line, rule, series, start, actions))
                    except Unlevelled as why:
                        refused.append(Refused(rule, series[start].day, str(why)))
        return Found(tuple(found), tuple(refused))


def finished(line: Line, series: Sequence[Bar], now: datetime) -> list[Bar]:
    """The bars closed by now: a bar of today only once its venue's closing auction is over."""
    today = now.astimezone(UTC).date()
    shut = venues.sessions(line.venue, today, today) == (today,)
    done = shut and now >= venues.hours(line.venue, today).auction
    return [bar for bar in series if bar.day < today or (bar.day == today and done)]


def newest(line: Line, series: Sequence[Bar], now: datetime) -> Found:
    """The events and refusals of the newest bar closed by now, and of no older one."""
    shown = finished(line, series, now)
    if not shown:
        return Found((), ())
    every, last = signals(line, shown), shown[-1].day
    return Found(
        tuple(s for s in every.signals if s.day == last),
        tuple(r for r in every.refused if r.day == last),
    )


def run(records: Path, home: Path, now: datetime, post: messenger.Post) -> str:
    """Each WATCHLIST line's newest events through the one door, each once by its name; a line
    the history database lacks, or a BUY refused for want of a stop, is named in the words and
    never stops the rest (pattern 20). A message counts as sent when the door itself took it."""
    path, read, missing, refused = history_bars.database(home), 0, list[str](), list[str]()
    sent = list[int]()

    def counted(text: str) -> int:
        sent.append(post(text))
        return sent[-1]

    for line in universe.WATCHLIST:
        try:
            series = bars.daily(path, line)
        except LookupError:  #: the store's word for a line it never held: named below
            missing.append(line.symbol)
            continue
        read += 1
        found = newest(line, series, now)
        refused += (f"{line.symbol} {r.rule} ({r.why})" for r in found.refused)
        for signal in found.signals:
            messenger.send(records, now, signal.name, signal.words, counted)
    return (
        f"hand signals: {read} lines read, {len(sent)} events sent, {len(missing)} lines missing"
        f"{': ' + ' '.join(missing) if missing else ''}"
        f"{'; refused, no stop above nothing: ' + '; '.join(refused) if refused else ''}"
    )


def main(argv: Sequence[str]) -> int:
    """`python -m lab.hand_signals <records> <data home>`: one round, its words printed."""
    if len(argv) != 2:
        sys.exit("usage: python -m lab.hand_signals <records> <data home>")
    records, home = map(Path, argv)
    post = messenger.telegram(os.environ)
    sys.stdout.write(run(records, home, datetime.now(UTC), post) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
