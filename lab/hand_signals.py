"""hand_signals - HIS HAND SIGNALS, READ ONLY (Phase 6; his Thu 3 Dec): for each line he watches
(`universe.WATCHLIST`, the one list of his lines) and each of four trend rules, the events of the
newest finished bar of each span read, daily and 1h (so a day like 3ANT's +43% is seen inside
the day), each told him once by Telegram through `messenger.send`. An hour is said only once
it is over, from the bars closed by then (B3).

BUY: entry the close, the first stop entry less 2 x ATR(20), R the entry less that stop, and TP1,
TP2, TP3 at 1R, 2R and 3R. While the trade is open the stop is a chandelier trail: the highest
high since entry less 3 x ATR(22), never moved down; it starts from the entry close, so the
highest high is never lower than the entry. TP1-3 are said on the bar whose high first
reaches each, STOP on the bar whose low reaches the trail, SELL when the rule itself exits.
A BUY whose stop would be at or under nothing (a 3x line after a crash) is refused, named in the
round's words, and never stops the other lines or rules (pattern 20).
Each line is told only its chosen rule's events (`lab.hand_choice`'s file, `CHOICE` in the data
home, read once on entry), each naming its luck-corrected chance (its walk kept in the file); a line
with no rule, or none in the file, is named in the round's words. Every line is also told the zoo's
daily rules on its daily bars (`intraday.ZOO_DAILY`, his 4 Dec: "the list of zoo strategies to
provide me with buy/sell signals that i can use manually"), each labelled zoo and not proven; a zoo
copy of a line's chosen rule is not said twice.
It places nothing: it imports no broker, order, book or placing module. No rule here has passed
the ladder, so every word ends by saying so (B6)."""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext
from enum import Enum
from pathlib import Path
from typing import NamedTuple

from desk import bars, intraday, messenger, venues
from desk.lines import Line
from desk.spans import EPOCH, SPANS, Timed
from desk.store import Bar
from desk.strategy import ARITHMETIC, STRATEGIES, WIRING, Action, _run
from lab import history_bars, stop_rules, universe

#: his three trend rules, and the desk's 9/21 exponential cross (WIRING; his 3 Dec ask)
TREND_RULES = ("supertrend_10_3", "breakout_20_10", "trend_50_200", "ema_9_21")
STOP_ATRS = 2  #: the first stop: entry less this many ATR(stop_rules.WINDOW)
TRAIL_ATRS, TRAIL_WINDOW = 3, 22  #: the chandelier: highest high less 3 x ATR(22)
READ_SPANS = (bars.DAILY, "1h")  #: the spans each line is read in: the day, and the hour
Candle = Bar | Timed  #: a day's bar, or an hour's named by its start
UNJUDGED = "paper test, don't trade"  #: no rule here has passed the ladder (B6)
CHOICE = "hand_choice.json"  #: `python -m lab.hand_choice`'s file, beside market_history.db
ZOO_FIGURE = "NOT proven (zoo, machinery test)"  #: the zoo is never judged (his 21 Nov)


@dataclass(frozen=True)
class Chosen:
    """The rules a line is told, and its proof in a phrase: the walk's detail stays in the file."""

    rules: tuple[str, ...]
    figure: str

    def __post_init__(self) -> None:
        if unknown := set(self.rules) - set(TREND_RULES) - set(intraday.ZOO_DAILY):
            raise ValueError(f"no hand rule named {sorted(unknown)}")


ALL_RULES = Chosen(TREND_RULES, "NOT proven (every rule, none chosen)")  #: no choice applied
UNRULED = Chosen((), "")  #: a line the choice file gives no rule: told the zoo's alone


def zoo(mine: Chosen) -> Chosen:
    """The zoo's daily rules a line is told beside its chosen ones: none that copies a chosen."""
    return Chosen(tuple(z for z in intraday.ZOO_DAILY if z[4:] not in mine.rules), ZOO_FIGURE)


class Event(Enum):
    """What a bar says of one rule's trade on one line."""

    BUY = "buy signal"
    TP1 = "TP1"
    TP2 = "TP2"
    TP3 = "TP3"
    STOP = "STOP"
    SELL = "sell signal"


TARGETS = (Event.TP1, Event.TP2, Event.TP3)
MARKS = {Event.BUY: "🟡", Event.STOP: "🔴", Event.SELL: "🔴"}  #: a target reached: 🟢
SIGNS = {"GBP": "£", "USD": "$"}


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
    span: str  #: one of READ_SPANS; an hour's bar is named by its start, a datetime
    bought: date  #: the trade's BUY bar (never said 'bought': he read it as an order placed)
    event: Event
    day: date
    levels: Levels
    trail: Decimal  #: the stop in force after this bar
    figure: str  #: what the rule's walk earned out of sample (`Chosen.figure`)

    @property
    def name(self) -> str:
        """Its name on the delivery record: one message per line, rule, trade and event."""
        if self.span == bars.DAILY:  #: the daily names as they were first recorded
            return f"hand {self.line.symbol} {self.rule} {self.bought} {self.event.name}"
        bought = f"{self.bought:%Y-%m-%d %H:%M} UTC"
        return f"hand {self.line.symbol} {self.rule} {self.span} {bought} {self.event.name}"

    @property
    def words(self) -> str:
        """What he reads in three short lines (his 4 Dec, O222): the event, its price, the bar
        and so its age; the stop and targets; the rule, its proof, and that it is unproven."""
        line, sign = self.line, SIGNS[self.line.currency]
        lever = f" ({line.leverage}x)" if line.leverage > 1 else ""
        prices = {Event.BUY: self.levels.entry, Event.STOP: self.trail}
        price = (prices | dict(zip(TARGETS, self.levels.targets, strict=True))).get(self.event)
        at = f" {sign}{_price(price)}" if price is not None else ""  #: a SELL: the rule's exit
        targets = " / ".join(map(_price, self.levels.targets))
        rule = re.sub(r"(?<=\d)_(?=\d)", "/", self.rule).replace("_", " ")  #: 20/10, zoo x
        return (
            f"{MARKS.get(self.event, '🟢')} {line.symbol}{lever} {self.event.value}{at} "
            f"({self.span} bar {moment(self.day)})\n"
            f"stop {sign}{_price(self.trail)} · targets {targets}\n"
            f"rule {rule} · {self.figure} · {UNJUDGED}"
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


def moment(when: date) -> str:
    """A bar's moment as he reads it: its weekday and day, an hour's start to the minute in UTC."""
    day = f"{when:%a} {when.day} {when:%b}"
    return f"{day} {when:%H:%M} UTC" if isinstance(when, datetime) else day


def _plain(bar: Candle) -> Bar:
    """A bar as the rules and the ATR read it: an hour's dated by the day it starts in."""
    if isinstance(bar, Bar):
        return bar
    return Bar(bar.start.date(), bar.open, bar.high, bar.low, bar.close, bar.volume)


def _when(bar: Candle) -> date:
    """A bar's name in time: its day, or an hour's start."""
    return bar.day if isinstance(bar, Bar) else bar.start


class _Tape(NamedTuple):
    """A line's bars of one span as the rules read them, beside each one's name in time."""

    span: str
    series: list[Bar]
    whens: list[date]


def _trade(
    line: Line, rule: str, tape: _Tape, start: int, actions: Sequence[Action], figure: str
) -> Iterator[Signal]:
    """One trade from its BUY at bar `start`: its events until its STOP or the rule's SELL.
    The bar's low is judged against the trail before the bar; the trail then takes its high."""
    span, series, whens = tape
    bought = series[start]
    levels = Levels(
        bought.close,
        bought.close - STOP_ATRS * stop_rules.atr(series[start - stop_rules.WINDOW : start + 1]),
    )
    top, trail, reached = bought.close, levels.stop, 0
    day = whens[start]
    yield Signal(line, rule, span, day, Event.BUY, day, levels, trail, figure)
    for n in range(start + 1, len(series)):
        bar, held = series[n], trail
        stopped = bar.low <= held
        if not stopped:
            top = max(top, bar.high)
            near = series[n - TRAIL_WINDOW : n + 1]
            trail = max(trail, top - TRAIL_ATRS * stop_rules.atr(near, TRAIL_WINDOW))
        while reached < len(TARGETS) and bar.high >= levels.targets[reached]:
            yield Signal(line, rule, span, day, TARGETS[reached], whens[n], levels, trail, figure)
            reached += 1
        if stopped or actions[n] is Action.SELL:
            event = Event.STOP if stopped else Event.SELL
            yield Signal(line, rule, span, day, event, whens[n], levels, trail, figure)
            return


def _span(series: Sequence[Candle]) -> str:
    """The span of a line's bars: daily, or the span its timed bars name."""
    return series[0].span if series and isinstance(series[0], Timed) else bars.DAILY


def signals(line: Line, series: Sequence[Candle], chosen: Chosen = ALL_RULES) -> Found:
    """Every event of each chosen rule's trades over a line's bars of one span, oldest first. A
    BUY before the history holds an ATR(22) is no trade here: its trail could not be set. One
    whose stop is not above nothing is refused, by rule and day; the rest go on."""
    with localcontext(ARITHMETIC):
        made = {**STRATEGIES, **WIRING, **intraday.ZOO_DAILY}
        found: list[Signal] = []
        refused: list[Refused] = []
        tape = _Tape(_span(series), [_plain(b) for b in series], [_when(b) for b in series])
        for rule in chosen.rules:
            actions = [d.action for d in _run(rule, made[rule](), line.symbol, tape.series)]
            for start, action in enumerate(actions):
                if action is Action.BUY and start >= TRAIL_WINDOW:
                    try:  #: Levels is made before the BUY is yielded: nothing half-said
                        found.extend(_trade(line, rule, tape, start, actions, chosen.figure))
                    except Unlevelled as why:
                        refused.append(Refused(rule, tape.whens[start], str(why)))
        return Found(tuple(found), tuple(refused))


def finished(line: Line, series: Sequence[Candle], now: datetime) -> list[Candle]:
    """The bars closed by now: an hour's once its hour is over, a bar of today only once its
    venue's closing auction is over."""
    if _span(series) != bars.DAILY:
        return [b for b in series if isinstance(b, Timed) and _end(b) <= now]
    today = now.astimezone(UTC).date()
    shut = venues.sessions(line.venue, today, today) == (today,)
    done = shut and now >= venues.hours(line.venue, today).auction
    days = [bar for bar in series if isinstance(bar, Bar)]
    return [bar for bar in days if bar.day < today or (bar.day == today and done)]


def _end(bar: Timed) -> datetime:
    """The moment a timed bar is over."""
    return bar.start + timedelta(seconds=SPANS[bar.span].seconds)


def newest(
    line: Line, series: Sequence[Candle], now: datetime, chosen: Chosen = ALL_RULES
) -> Found:
    """The events and refusals of the newest bar closed by now, and of no older one."""
    shown = finished(line, series, now)
    if not shown:
        return Found((), ())
    every, last = signals(line, shown, chosen), _when(shown[-1])
    return Found(
        tuple(s for s in every.signals if s.day == last),
        tuple(r for r in every.refused if r.day == last),
    )


def choices(path: Path) -> dict[str, Chosen]:
    """Each line's chosen rule from `lab.hand_choice`'s file, by symbol, its proof said as its
    luck-corrected chance: a row with no rule (or a refused row) is told no rule. A missing or
    malformed file raises: nothing is said unchosen. No rule here has passed the ladder (B6)."""
    rows = json.loads(path.read_text(encoding="utf-8"))["lines"]  # bounded: a row a line
    return {
        r["line"]: Chosen((r["rule"],), f"NOT proven (luck {r['corrected']:.2f})")
        if r["rule"]
        else UNRULED
        for r in rows
    }


def _read(path: Path, line: Line, span: str, now: datetime) -> Sequence[Candle]:
    """A line's bars of one span through the one door, the hours those started before now."""
    if span == bars.DAILY:
        return bars.daily(path, line)
    return bars.timed(path, line, span, EPOCH, now)


def run(records: Path, home: Path, now: datetime, post: messenger.Post) -> str:
    """Each WATCHLIST line's newest events of each span by its chosen rule (`CHOICE` in
    `home`), and its daily bars by the zoo's (`zoo`), each once by its name; a line with no rule,
    a line or span the history database lacks, or a BUY refused for want of a stop, is named in
    the words and never stops the rest (pattern 20). A message counts as sent when the door
    itself took it. Lines read and missing count the daily bars."""
    path, refused, sent = history_bars.database(home), list[str](), list[int]()
    lacked: dict[str, list[str]] = {span: [] for span in READ_SPANS}
    chosen = choices(home / CHOICE)
    unruled = [ln.symbol for ln in universe.WATCHLIST if not chosen.get(ln.symbol, UNRULED).rules]

    def counted(text: str) -> int:
        sent.append(post(text))
        return sent[-1]

    for line, span in ((line, span) for line in universe.WATCHLIST for span in lacked):
        try:
            series = _read(path, line, span, now)
        except LookupError:  #: the store's word for a line or span it never held: named below
            lacked[span].append(line.symbol)
            continue
        mine = chosen.get(line.symbol, UNRULED)
        said = "" if span == bars.DAILY else f" {span}"
        for told in (mine, zoo(mine)) if span == bars.DAILY else (mine,):
            found = newest(line, series, now, told)
            refused += (f"{line.symbol} {r.rule}{said} ({r.why})" for r in found.refused)
            for signal in found.signals:
                messenger.send(records, now, signal.name, signal.words, counted)
    missing, hour = lacked[bars.DAILY], READ_SPANS[1]
    read = len(universe.WATCHLIST) - len(missing)
    return (
        f"hand signals: {read} lines read, {len(sent)} events sent, {len(missing)} lines missing"
        f"{': ' + ' '.join(missing) if missing else ''}"
        f"{f'; no {hour} bars: ' + ' '.join(lacked[hour]) if lacked[hour] else ''}"
        f"{'; no chosen rule: ' + ' '.join(unruled) if unruled else ''}"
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
