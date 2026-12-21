"""simcity_world - SIMCITY'S WORLD AND ITS DESK: one world's pretend broker, faults drawn at its
door and counted; one desk's life in that world, its days and the promises judged on each; and the
world's market, its days dealt again and opened by gaps from each line's own history."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from desk import book, day, day_money, halt, orders
from desk.broker import RANDOM_FAULTS, Crash, Fault, Pretend, Report
from desk.lines import YARDSTICK, Line
from desk.orders import HOLDINGS, Order, Sale, Settings, pennies
from desk.simcity_census import Census
from desk.simcity_night import Archive
from desk.simcity_night import _market as dealt
from desk.store import Bar
from desk.store_parts import upto

Rates = Mapping[str, Decimal]  #: the pounds per unit of each currency, every day of the night

FAULTY = 4  #: of the orders at the broker's door, one in so many finds a fault waiting
RESTART = "the desk dies mid-send and is started again"


class _Counted(Pretend):
    """One world's pretend broker: one in FAULTY orders finds a seeded fault waiting, counted."""

    def __init__(self, archive: Archive, rng: random.Random) -> None:
        super().__init__(archive, {})
        self._rng, self.met = rng, Counter[Fault | None]()
        self.buys = 0  #: the orders to buy that reached the door
        self.bought = Counter[str]()  #: and of which line each was

    def place(self, order: Order | Sale) -> Report:
        self.buys += isinstance(order, Order)
        self.bought[order.line.symbol] += isinstance(order, Order)
        if self._rng.randrange(FAULTY) == 0:
            self._faults[order.line.symbol] = self._rng.choice(RANDOM_FAULTS)
        waiting = self._faults.get(order.line.symbol)
        try:
            return super().place(order)
        finally:  #: counted however the order ended, an error raised to the desk too
            self.met[None if order.line.symbol in self._faults else waiting] += 1

    def reopen(self, on: date, market: Archive) -> None:
        """The market's bars for the day as the world has made them again."""
        self._bars.update(
            {(x.symbol, b.day): b for x, bars in market.items() for b in bars if b.day == on}
        )

    def retest(self, symbol: str, on: date) -> None:
        """The day's bar as the world made it again is tried against the line's resting stop."""
        self._test(symbol, self._bars.get((symbol, on)))

    def lose_stop(self, symbol: str) -> Callable[[], None]:
        """Cancel a resting stop by hand; what is given back puts it back as it was."""
        stop = self._stops[symbol]
        self.cancel_stop(symbol)
        return lambda: self.put_stop_back(symbol, stop.level)


class _Life:
    """One desk's life in one world: its market, its broker, and its promises kept or not."""

    def __init__(
        self,
        desk: Path,
        archive: Archive,
        room: Settings,
        rates: Rates,
        seed: int,
        census: Census,
        planted: str = "",
    ) -> None:
        self.desk, self.room, self.rates, self.seed, self.census = desk, room, rates, seed, census
        self.rng = random.Random(seed)  # noqa: S311 - a repeatable draw, not a secret
        self.market = _market(archive, self.rng)
        self.pretend = _Counted(self.market, self.rng)
        self.began = self.market[YARDSTICK][0].day if YARDSTICK in self.market else date.min
        self.left = {x.symbol for x, bars in self.market.items() if bars[0].day > self.began}
        self.records, self.deaths, self.trips = list[day.Record](), 0, 0
        self.taken = dict[str, str]()  #: a line whose stop the drill took: the buy it lay under
        self.acts = set[
            tuple[str, str, date]
        ]()  #: what else the drill did: its kind, to what, when
        self.unproved = list[str]()  #: each day's: why it is not shown to be the drill's (proof)
        self.caused = list[str]()  #: each day's record: the faults met that day, else its scenario
        self.kept, self.done, self.held = dict[str, bool](), set[str](), set[str]()
        self.owing = set[str]()  #: scenarios drawn, not lived yet: owed until a night lives them
        self.planted = (
            planted  #: a weekend's deliberate break: the name of the gap promise made wrong
        )
        self.stopped = ""  #: the day the desk said it could not go on, and its words

    def begun(self, on: date) -> list[Line]:
        """The lines with a bar before the day, by name: the only lines a scenario may choose."""
        return sorted(
            (x for x, bars in self.market.items() if bars[0].day < on), key=lambda x: x.symbol
        )

    def settle(self, scenario: str, ran: bool) -> None:
        """A drawn scenario lived is done; one that could not run today stays owed."""
        self.done |= {scenario} if ran else set()
        self.owing = self.owing - {scenario} if ran else self.owing | {scenario}

    def promise(self, words: str, kept: bool) -> None:
        self.kept[words] = kept and self.kept.get(words, True)

    def _bought(self, symbol: str) -> str:
        """The line's newest buy in the desk's book, by its execution id; "" for none."""
        buys = (f for f in reversed(book.fills(self.desk)) if f.symbol == symbol)
        return next((f.execution_id for f in buys if f.quantity > 0), "")

    def took(self, symbol: str) -> None:
        """THE DRILL SAYS, as it does it, that it takes the stop off a line."""
        self.taken[symbol] = self._bought(symbol)

    def proof(self, record: day.Record, on: date) -> str:
        """WHY AN UNCLEAN DAY IS NOT SHOWN TO BE THE DRILL'S OWN, "" when it is (or was clean). It
        is only when the desk's shares are the broker's, line by line, each stop rests for them but
        one the drill took from under that same buy and none has rested since, no order is
        working or was sent twice, no promise is broken, and the drill wrote down the act behind
        every line the record names. Nothing is worked out afterwards; what is not shown is not."""
        held, mine = book.positions(self.desk), dict(self.pretend.holdings())
        stops, sent = dict(self.pretend.stops()), self.pretend.submitted()
        taken = {s: buy for s, buy in self.taken.items() if s not in stops and s in held}
        self.taken = {s: buy for s, buy in taken.items() if buy and buy == self._bought(s)}
        if record.profit is not None:
            return ""
        if held != mine:
            return "the desk's shares are not the broker's"
        if {s for s in held | stops if held.get(s) != stops.get(s)} - self.taken.keys():
            return "a stop is missing or wrong, and not by the drill"
        if self.pretend.working() or len(set(sent)) != len(sent):
            return "an order is left working or was sent twice"
        if not all(self.kept.values()):
            return "a promise is broken in the world"
        if not all(self._acted(m, on) for m in record.mismatches):
            return "the drill wrote down no act behind it"
        return ""

    def _acted(self, mismatch: str, on: date) -> bool:
        """Whether the drill wrote down its act behind a line the record names: the stop it took,
        shares it put there that day, a close it withheld that day, or the rate of the day named
        (a fill owed its rate is named with its id, and its day is the fill's)."""
        symbol, _, fill = mismatch.partition(":")[0].partition(" ")
        if mismatch.endswith(day_money.NO_CLOSE_OWED):
            return ("close", symbol, on) in self.acts
        if mismatch.endswith(day_money.NO_RATE_OWED):
            on = next((f.day for f in book.fills(self.desk) if f.execution_id == fill), on)
            money = {x.symbol: x.currency for x in self.market}
            return ("rate", money.get(symbol, ""), on) in self.acts
        return symbol in self.taken or ("shares", symbol, on) in self.acts

    def attempt(self, on: date) -> day.Record:
        """The desk's day alone, from the data saved by its end: no promise is judged on it."""
        saved = {
            x: list(bars[: upto(bars, on)]) for x, bars in self.market.items() if bars[0].day < on
        }
        return self._run(saved, on)

    def live(self, on: date) -> day.Record:
        """One day whole, and its record."""
        scenario, buys = self.census.scenario, self.pretend.bought.copy()
        met = self.pretend.met.copy()
        record = self.attempt(on)
        self.census.now(scenario)
        odd = {m for m in record.mismatches if not day_money.is_owed(m)} - book.adopted(
            self.desk, on
        )
        quiet = not any(self.pretend.bought[name] > buys[name] for name in odd)
        self.promise("nothing is bought on a line the book is not the broker's on", quiet)
        held, stopped = book.positions(self.desk), dict(self.pretend.stops())
        net = Counter[str]()  #: shares of a stranger's not sold: none of the desk's lines
        for f in book.fills(self.desk):
            net[f.symbol] += f.quantity * (orders.strategy_of(f.order_id) == "stranger")
        own = len(held.keys() - {s for s, n in net.items() if n > 0})
        self.promise(f"never more than {HOLDINGS} lines are held", own <= HOLDINGS)
        self.promise("no order is left working at a day's end", not self.pretend.working())
        bare = {*held} - {*stopped} - {*record.mismatches}
        self.promise("a line held with no stop at the broker is named that day", not bare)
        mine = dict(self.pretend.holdings())  #: a line whose shares are not the book's is not
        told = {b.reason.partition(":")[0] for b in halt.morning(self.desk, on)[halt.Blocker.BOOK]}
        untold = {s for s, n in held.items() if s not in stopped and mine.get(s) == n} - told
        self.promise("a line held with no stop is on that day's list, with its stop", not untold)
        named = odd and held == stopped == mine
        self.promise("no line is named on a day the book is the broker's", not named)
        faults = sorted(f.name for f, n in self.pretend.met.items() if f and n > met[f])
        self.caused.append(", ".join(faults) or scenario or "")
        self.records.append(record)
        self.unproved.append(self.proof(record, on))
        return record

    def _run(self, saved: Archive, on: date) -> day.Record:
        try:
            return day.run(self.desk, saved, self.pretend, self.room, on, self.rates, True)
        except Crash:  #: the desk died mid-send: it is started again, and runs the same day
            self.deaths += 1
            self.census.now(RESTART)
            return self._run(saved, on)


def history(bars: Sequence[Bar]) -> list[Decimal]:
    """The line's own gaps in the saved days: each open over the close before it."""
    return [b.open / a.close for a, b in pairwise(bars)]


def _market(archive: Archive, rng: random.Random) -> dict[Line, tuple[Bar, ...]]:
    """A WORLD'S MARKET with its overnight gaps: the days dealt again (simcity_night), then each
    day opened away from the world's close before it by a gap drawn from the line's own saved
    history before that day, point-in-time; a copy of the world's draw does it, so no other
    draw moves. A line's first day, with no history before it, keeps the open it was dealt."""
    market, draw = dealt(archive, rng), random.Random()  # noqa: S311 - a repeatable draw
    draw.setstate(rng.getstate())
    for line, bars in market.items():
        gaps = history(archive[line])
        for at in range(1, len(bars)):
            if gaps[: at - 1]:
                start = pennies(bars[at - 1].close * draw.choice(gaps[: at - 1]))
                bars = (*bars[:at], widen(bars[at], start), *bars[at + 1 :])
        market[line] = tuple(bars)
    return market


def widen(bar: Bar, start: Decimal) -> Bar:
    """The bar opened at start, its range stretched to hold the open."""
    return replace(bar, open=start, high=max(bar.high, start), low=min(bar.low, start))
