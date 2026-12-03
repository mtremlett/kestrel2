"""hand_signals - HAND SIGNALS, THE LEVELS (his Thu 3 Dec: "manual buy/sell/tp1/tp2/tp3 telegram
signals"; B6): for one line's daily bars, what each of his three trend rules says on the NEWEST bar
only, for him to trade by hand. A BUY names its entry (that close), its stop two ATRs under it and
three targets one, two and three risks over it; while the rule holds, a level a bar first reaches is
told once (a stop ends the trade, a target does not), and the rule's exit is a SELL. Pure and
read-only: it sends, books and places nothing; machinery until a rule passes the ladder, so no rule
is picked as the best and every word ends "machinery, unjudged: not advice"."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum

from desk import strategy
from desk.orders import pennies  #: the one rounding policy; orders.py itself sends nothing
from desk.store import Bar
from desk.strategy import Action
from lab import stop_rules

HIS_RULES = ("supertrend_10_3", "breakout_20_10", "trend_50_200")  #: his three, none the best
TIMEFRAME = "daily"
ATRS = 2  #: the stop's distance under the entry, in ATRs (`stop_rules.atr`); one risk, R
UNJUDGED = "machinery, unjudged: not advice"


class Kind(Enum):
    """What a newest bar says of a trade."""

    BUY = "BUY"
    TP1 = "TP1"
    TP2 = "TP2"
    TP3 = "TP3"
    STOP = "STOP"
    SELL = "SELL"


TARGETS = (Kind.TP1, Kind.TP2, Kind.TP3)


@dataclass(frozen=True)
class Levels:
    """A trade's published prices, each rounded once to the penny."""

    entry: Decimal
    stop: Decimal
    targets: tuple[Decimal, Decimal, Decimal]


def levels(bars: Sequence[Bar]) -> Levels:
    """The levels of a buy on the last of `bars`: entry its close, stop ATRS ATRs under it."""
    entry = bars[-1].close
    risk = ATRS * stop_rules.atr(bars)
    one, two, three = (pennies(entry + n * risk) for n in (1, 2, 3))
    return Levels(pennies(entry), pennies(entry - risk), (one, two, three))


@dataclass(frozen=True)
class Event:
    """One thing a newest bar says, named so the messenger's record tells it once."""

    symbol: str
    rule: str
    entry_day: date
    kind: Kind
    day: date
    levels: Levels

    @property
    def name(self) -> str:
        """`hand <line> <rule> <entry day> <event>`: one per line, rule, trade and event."""
        return f"hand {self.symbol} {self.rule} {self.entry_day} {self.kind.value}"

    @property
    def words(self) -> str:
        """What he reads: the event, the rule and timeframe, the entry, stop and targets."""
        lv = self.levels
        one, two, three = lv.targets
        return (
            f"{self.kind.value} {self.symbol} on {self.day}: {self.rule}, {TIMEFRAME} bars; "
            f"entry {lv.entry} ({self.entry_day}), stop {lv.stop}, "
            f"TP1 {one}, TP2 {two}, TP3 {three}. {UNJUDGED}"
        )


def events(symbol: str, bars: Sequence[Bar]) -> tuple[Event, ...]:
    """Every event the newest of a line's daily bars gives, rule by rule of HIS_RULES."""
    decided = strategy.decide({symbol: bars})
    return tuple(
        event
        for rule in HIS_RULES
        for event in _trade(symbol, rule, bars, [d.action for d in decided if d.strategy == rule])
    )


def _trade(symbol: str, rule: str, bars: Sequence[Bar], actions: list[Action]) -> Iterator[Event]:
    """The newest bar's events of the rule's last trade: its buy, the levels it first reaches
    while the rule holds (a stop ends it), and the rule's exit."""
    buys = [n for n, action in enumerate(actions) if action is Action.BUY]
    if not buys:
        return
    start, last = buys[-1], len(bars) - 1
    lv = levels(bars[: start + 1])
    said, reached = [Kind.BUY], set[Kind]()
    for n in range(start + 1, last + 1):
        high, low = bars[n].high, bars[n].low
        said = [
            k for k, t in zip(TARGETS, lv.targets, strict=True) if k not in reached and high >= t
        ]
        reached.update(said)
        said += [Kind.STOP] if low <= lv.stop else []
        said += [Kind.SELL] if actions[n] is Action.SELL else []
        if n < last and (Kind.STOP in said or Kind.SELL in said):
            return  #: the trade ended before the newest bar
    yield from (Event(symbol, rule, bars[start].day, k, bars[last].day, lv) for k in said)
