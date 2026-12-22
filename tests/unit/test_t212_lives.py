"""THE RANDOM LIVES (his 22 Dec 2026): thousands of made-up holdings, each on its own made-up
prices, looked at as the watch looks at his, with fixed seeds. At EVERY look the promises below
hold, whatever he does, whatever cannot be read and whichever messages do not reach his phone."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from desk.store import Bar
from desk.t212_dip import Gap
from desk.t212_one import (
    BACK,
    FOLLOWS,
    STEP,
    Kind,
    Mind,
    One,
    Order,
    Seen,
    bare,
    decide,
    tick,
    utter,
)
from desk.t212_track import Holding, Plan

LIVES, LOOKS, A_DAY = 3000, 48, 12
FIRST = date(2026, 12, 1)
SELLS = (Kind.ALL, Kind.HALF, Kind.THIRD)
SAID = re.compile("|".join(k.value for k in SELLS) + r"|SET STOP|set a new stop|cancel your")


@dataclass
class Life:
    """One made-up holding and the man who holds it; `phone` is what has reached him."""

    r: random.Random
    unit: str = "GBP"
    price: Decimal = Decimal(100)
    shares: Decimal = Decimal(9)
    cost: Decimal = Decimal(100)
    stops: tuple[tuple[Decimal, Decimal], ...] = ()
    mind: Mind | None = None
    phone: One | None = None
    lows: list[tuple[datetime, Decimal]] = field(default_factory=list)
    highs: list[Decimal] = field(default_factory=lambda: [Decimal(100)])
    gap: Gap | None = None
    split: date | None = None
    doubt: int = 0
    unplanned: int = 0
    owed: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        r = self.r
        self.price = self.cost = Decimal(r.choice(("0.05", "1.37", "100", "842.5")))
        self.unit = r.choice(("GBP", "GBX"))
        self.first = self.cost * Decimal(r.choice(("0.8", "0.9", "0.97")))
        self.highs = [self.cost]
        self.dip = None if r.random() < 0.3 else Decimal(r.choice(("0.02", "0.05", "0.1")))
        self.reads = r.random() > 0.3  #: whether his pending stops can be read at all
        self.obeys = r.choice((0.0, 0.3, 0.9))
        self.wild = r.choice((2, 6, 20))  #: thousandths a step of the price
        self.lost = r.choice((0.0, 0.0, 0.3))
        self.shares = Decimal(r.choice((1, 9, 10))) + Decimal(r.choice(("0", "0.3333")))
        kind = r.random()
        if kind > 0.4:
            loose = Decimal(r.choice(("0.7", "0.9", "0.99")))  #: too loose, fair, too tight
            self.stops = ((self.cost * loose, self.shares * Decimal(r.choice(("1", "0.5")))),)

    def plan(self, held: Holding, day: date) -> Plan | str:
        if self.unplanned:
            return "its daily bars not read"
        risk = max(held.cost - self.first, held.cost / 50)
        tps = (held.cost + risk, held.cost + 2 * risk, held.cost + 3 * risk)
        high = max(self.highs[:-1], default=Decimal(0))
        hit = sum(high >= tp for tp in tps)
        stop = max(self.first, high * Decimal("0.85"), (self.first, held.cost, *tps)[hit])
        bar = Bar(day, *(self.price,) * 4, 1)
        return Plan(held, bar, risk, stop, risk, tps, hit, Decimal(0), Decimal(0))

    def moves(self, at: datetime, opens: bool) -> None:
        """The price's own way from the look before, a low of it kept, with a gap up some days."""
        r, before = self.r, self.price
        if opens:
            self.highs.append(self.price)
            if r.random() < 0.3:
                self.price *= 1 + Decimal(r.randint(50, 200)) / 1000
                self.gap = Gap(at.date(), before, self.price, self.price)
        self.lows = []
        for i in range(6):
            self.price *= 1 + Decimal(r.randint(-self.wild, self.wild)) / 1000
            self.lows.append((at - timedelta(seconds=170 - 25 * i), self.price))
            self.highs[-1] = max(self.highs[-1], self.price)
            if self.gap:
                self.gap = replace(self.gap, high=max(self.gap.high, self.price))
        if r.random() < 0.003:
            self.splits(at.date())
        self.unplanned = max(self.unplanned - 1, 0) or (r.random() < 0.01) * 3
        self.doubt = max(self.doubt - 1, 0) or (r.random() < 0.005) * 4

    def splits(self, day: date) -> None:
        """A share split, ten for one, recorded: his shares, his stops and every price with it."""
        self.price, self.cost, self.first = self.price / 10, self.cost / 10, self.first / 10
        self.shares, self.split, self.lows, self.gap = self.shares * 10, day, [], None
        self.highs = [x / 10 for x in self.highs]
        self.stops = tuple((x / 10, n * 10) for x, n in self.stops)

    def acts(self) -> None:
        """What becomes of his shares since the look before: his own stop fills, he buys, he drops a
        stop, or he does what his phone last said, all of it or half way."""
        r = self.r
        sold = sum((n for x, n in self.stops if x >= self.price), Decimal(0))
        self.shares = max(self.shares - sold, Decimal(0))
        self.stops = tuple(x for x in self.stops if x[0] < self.price)
        if self.shares and r.random() < 0.02:
            more = Decimal(r.choice((1, 5)))
            self.cost = (self.shares * self.cost + more * self.price) / (self.shares + more)
            self.shares += more
        if r.random() < 0.02:
            self.stops = ()
        if self.phone and r.random() < self.obeys:
            self.obeyed(self.phone.order)

    def obeyed(self, o: Order) -> None:
        """What his phone last said, done as the app lets him: a stop cancelled comes first."""
        r, level = self.r, o.level if o.level and o.level < self.price else None
        if o.cancel and self.stops:
            self.stops = ()
            if r.random() < 0.5:  #: half way: cancelled, and nothing done yet
                return
        if o.kind in SELLS and not self.stops:
            self.shares -= min(o.shares, self.shares)
            if r.random() < 0.5:  #: half way: sold, and no new stop yet
                return
        if level and self.shares and o.kind is not Kind.NOTHING:
            kept = tuple(x for x in self.stops if x[0] >= level)
            left = self.shares - sum((n for _, n in kept), Decimal(0))
            self.stops = (*kept, (level, left)) if left > 0 else kept

    def look(self, at: datetime) -> One:
        held = Holding("X", "TST", self.shares, self.cost, FIRST, self.unit)
        since = self.mind.since if self.mind else None
        stop = self.mind.stop if self.mind else None
        lows = [x for x in self.lows if stop and since and x[0] > since and x[1] <= stop]
        missing = () if self.dip else (("dip", "normal dip not known: 3 sessions held"),)
        read = self.reads and self.r.random() > 0.05
        seen = Seen(
            at,
            at.date(),
            held,
            self.price,
            self.stops if read else None,
            self.plan(held, at.date()),
            self.dip,
            self.gap,
            missing,
            "the price went to 1.6 times its last" if self.doubt else "",
            self.split,
            min(lows, key=lambda x: x[1]) if lows else None,
        )
        return decide(seen, self.mind)


def _check(one: One, life: Life) -> None:
    """Every promise, at one look, before its message goes."""
    s, o, was, phone, now = one.seen, one.order, one.was, life.phone, one.mind
    words, below = utter(one), "\n".join([*(w for _, w in one.events), *one.troubles.values()])
    assert words.startswith(o.kind.value)
    assert sum(k.value in words for k in Kind) == 1  #: one instruction
    assert not SAID.search(below), below  #: and none among the facts
    assert not re.search(r"£0\.0+(?!\d)|\b0\.0+p", words + below), words + below
    assert o.shares <= s.held.shares
    if o.level is not None and s.stops is not None:  #: never a lower stop than his own
        own = max((at for at, _ in s.stops if at < s.price), default=Decimal(0))
        assert bare(s, o.level) if o.kind is Kind.SET else o.level >= own
    assert one.news or phone and set(one.troubles) <= set(phone.troubles)  #: nothing in silence
    if was and was.stop and now.out and not was.out and not one.anew and was.split == now.split:
        assert phone and phone.mind.stop == was.stop == now.stop  #: told him before it was hit
    _due(one)
    _follows(one, phone)
    if phone:
        _not_undone(one, phone)
        if not one.news:
            _still_true(one, phone)


def _due(one: One) -> None:
    """What his rules ask for at this look, worked out here a second time."""
    s, o, was, now = one.seen, one.order, one.was, one.mind
    if s.doubt:
        assert o.kind is Kind.NOTHING
        return
    if now.stop and s.price <= now.stop:
        assert o.kind is Kind.ALL
    if was and was.taken is not None and not isinstance(s.plan, str) and not one.anew:
        fresh = [tp for tp in s.plan.tps[was.taken :] if s.price >= tp]
        if fresh and not now.trails and was.split == now.split:
            sale = Kind.ALL if fresh[-1] == s.plan.tps[-1] else Kind.THIRD
            assert list(Kind).index(o.kind) <= list(Kind).index(sale)
    if s.gap and was and s.gap.day == s.day and max(was.gap or FIRST, was.past or FIRST) < s.day:
        assert o.kind in (Kind.ALL, Kind.HALF) or s.held.shares <= now.start * Decimal("0.52")
    if was and was.stop and now.stop and now.stop > was.stop and not one.anew:
        assert was.stop * (1 + STEP) <= now.stop <= s.price / (1 + STEP)
    if o.kind in SELLS and s.stops is not None:  #: a stop covers what is to go, or it does not
        covered = sum((n for _, n in s.stops), Decimal(0))
        assert bool(o.cancel) == (covered + o.shares > s.held.shares and bool(s.stops))
    kept = now.order.kind if now.order else None
    assert kept is o.kind or s.stops is None and {kept, o.kind} == {Kind.SET, Kind.NOTHING}


def _follows(one: One, phone: One | None) -> None:
    """Once told that the stop follows the price up, it does, or he is told that it ends."""
    s, was, now = one.seen, one.was, one.mind
    if s.doubt or was is None or now.out or now.ended:
        return
    if phone and phone.mind.trails:
        ends = any("no longer trails" in w for _, w in one.events)
        assert now.trails or ends or phone.mind.split != now.split
    if now.trails and now.stop and now.dip and now.high > was.top:
        trail = tick(now.high * (1 - now.dip), s.held.unit) or Decimal(0)
        assert trail * (1 + STEP) > s.price or now.stop * (1 + STEP) > trail


def _not_undone(one: One, phone: One) -> None:
    """Within 1 per cent, with nothing done by him and no new fact, nothing told is taken back."""
    s, was, o, p = one.seen, phone.seen, one.order, phone.order
    same = (s.held, s.stops, s.day, s.gap, s.doubt) == (was.held, was.stops, was.day, was.gap, "")
    if same and type(s.plan) is type(was.plan) and abs(s.price / was.price - 1) < STEP:
        kinds = list(Kind)
        assert p.kind is Kind.SET or kinds.index(o.kind) <= kinds.index(p.kind), (p, o)
        assert p.level is None or o.level is None or o.level >= p.level, (p, o)
    if o.kind is p.kind and p.cancel and o.cancel == ():  #: half way: the step left is named
        assert one.news and "cancel" not in utter(one)


def _still_true(one: One, phone: One) -> None:
    """No word at this look: the last on his phone is still the truth."""
    o, p = one.order, phone.order
    assert phone.mind.stop == one.mind.stop
    if o.kind in SELLS:
        assert (p.kind, p.shares) == (o.kind, o.shares)
    elif o.kind is Kind.SET:
        assert one.seen.stops is None or (p.kind, p.level) == (o.kind, o.level)
    else:
        assert p.kind in (Kind.SET, Kind.NOTHING)


def _lived(seed: int) -> set[str]:
    """One life from its first look to its last; the kinds of thing that came up in it."""
    life = Life(random.Random(seed))  # noqa: S311 - made-up lives, no secret
    met = set[str]()
    for i in range(LOOKS):
        day, slot = divmod(i, A_DAY)
        at = datetime(2026, 12, 2 + day, 8, 3, tzinfo=UTC) + timedelta(minutes=3 * slot)
        life.moves(at, slot == 0 and i > 0)
        life.acts()
        if life.shares <= 0:
            return met | {"gone"}
        if i and life.r.random() < 0.05:  #: a look missed
            met.add("missed")
            continue
        one = life.look(at)
        _check(one, life)
        delivered = life.r.random() >= life.lost
        if one.news and not delivered:
            met.add("lost")
            life.owed += [
                w for when, w in one.events if when == at and BACK not in w and w != FOLLOWS
            ]
        if one.news and delivered:
            told = [w for _, w in one.events]
            assert not [w for w in life.owed if w not in told]  #: late, and never lost
            times = [when for when, _ in one.events]
            assert times == sorted(times)
            life.owed, life.phone = [], one
            assert one.mind.order == one.order or one.seen.stops is None
            met.add(one.order.kind.value)
        life.mind = one.after(delivered or not one.news)
        assert life.phone is None or life.mind.stop in (None, life.phone.mind.stop)
        met |= {"split doubt"} if one.seen.doubt else set()
    return met | ({"split"} if life.split else set())


def test_in_thousands_of_random_lives_every_promise_holds_at_every_look() -> None:
    met: dict[str, int] = {}
    for seed in range(LIVES):
        try:
            for what in _lived(seed):
                met[what] = met.get(what, 0) + 1
        except AssertionError as err:
            raise AssertionError(f"life {seed}: {err}") from err
    #: The lives do meet what they are for.
    assert set(met) == {*(k.value for k in Kind), "gone", "missed", "lost", "split doubt", "split"}
    assert min(met.values()) > LIVES // 50, met
