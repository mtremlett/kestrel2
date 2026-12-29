"""THE RANDOM LIVES (his 22 Dec 2026): made-up holdings on made-up prices, seeds fixed. At EVERY
look the promises below hold, whatever he does, cannot be read, or does not reach his phone."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from desk import t212_one
from desk.store import Bar
from desk.t212_dip import Gap
from desk.t212_one import FOLLOWS, WITHDRAWN, Kind, Mind, One, Order, Seen, bare, tick, utter
from desk.t212_track import Holding, Plan, shown

LIVES, DAYS, D, STEP = 2000, 6, Decimal, Decimal("0.01")
FIRST = date(2026, 12, 1)
SELLS = tuple(k for k in Kind if k.value.startswith("SELL"))
SAID = re.compile("|".join(k.value for k in SELLS) + r"|SET STOP|set a new stop|cancel your")
PASSING = (WITHDRAWN[:10], FOLLOWS[:10])  #: said only once it is known to have reached him


@dataclass
class Life:
    """One made-up holding and the man who holds it; `phone` is what has reached him."""

    r: random.Random
    stops: tuple[tuple[Decimal, Decimal], ...] = ()
    limits: tuple[tuple[Decimal, Decimal], ...] = ()
    mind: Mind | None = None
    phone: One | None = None
    gap: Gap | None = None
    split: date | None = None
    peak: Decimal = D(0)  #: the highest price at a look, begun anew when he buys
    owed: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        r = self.r
        self.price = self.cost = D(r.choice(("0.05", "1.37", "100", "842.5")))
        self.first = self.cost * D(r.choice(("0.8", "0.9", "0.97")))
        self.high = self.cost * D(r.choice(("1", "1", "1.25", "1.7")))  #: before the first look
        self.dip = None if r.random() < 0.4 else D(r.choice(("0.02", "0.05", "0.1")))
        self.unit, self.reads = r.choice(("GBP", "GBX")), r.random() > 0.3  #: his stops, at all
        self.obeys, self.wild = r.choice((0.0, 0.3, 0.9)), r.choice((2, 6, 20))
        self.doubt = self.unplanned = self.falls = self.bought = 0  #: how many looks more
        self.lost, self.never = r.choice((0.0, 0.0, 0.3)), r.random() < 0.1  #: no plan, ever
        self.shares = D(r.choice(("1", "9", "10", "9.3333")))
        if r.random() > 0.4:  #: too loose, fair, too tight; on all of it or on half
            level, part = D(r.choice(("0.7", "0.9", "0.99"))), D(r.choice(("1", "0.5")))
            self.stops = ((self.cost * level, self.shares * part),)

    def plan(self, held: Holding, day: date) -> Plan | str:
        if self.unplanned or self.never:
            return "its daily bars not read"
        risk = max(held.cost - self.first, held.cost / 50)
        tps = (held.cost + risk, held.cost + 2 * risk, held.cost + 3 * risk)
        hit, last = sum(self.high >= tp for tp in tps), Bar(day, *(self.price,) * 4, 1)
        #: The function is to read the last field, `swing`, and never the stop as lifted.
        return Plan(held, last, risk, tps[2], risk, tps, hit, D(0), D(0), self.swing())

    def swing(self) -> Decimal:
        return max(self.first, self.high * D("0.8"))

    def moves(self, at: datetime, opens: bool) -> None:
        r, before = self.r, self.price
        if opens:
            self.high = max(self.high, self.price)
            way = r.choice((1, -1, 0, 0, 0))
            self.price *= 1 + D(r.randint(50, 200)) / 1000 * way
            self.gap = Gap(at.date(), before, self.price, self.price) if way > 0 else self.gap
            if r.random() < 0.3:  #: measured anew, and perhaps for the first time
                self.dip = D(r.choice(("0.02", "0.05", "0.1")))
        self.lows = list[tuple[datetime, Decimal]]()
        for i in range(6):
            self.price *= 1 + D(-5 if self.falls else r.randint(-self.wild, self.wild)) / 1000
            self.lows.append((at - timedelta(seconds=170 - 25 * i), self.price))
            if self.gap:
                self.gap = replace(self.gap, high=max(self.gap.high, self.price))
        if r.random() < 0.004 and self.split != at.date():
            self.splits(at.date(), D(r.choice(("10", "2", "1.25", "0.1"))))
        self.falls = max(self.falls - 1, 0)
        self.unplanned = max(self.unplanned - 1, 0) or (r.random() < 0.01) * 3
        self.doubt = max(self.doubt - 1, 0) or (r.random() < 0.005) * 4

    def splits(self, day: date, by: Decimal) -> None:
        """A split, recorded, or seen in his account alone: in doubt for some looks."""
        self.price, self.cost, self.first = self.price / by, self.cost / by, self.first / by
        self.high, self.peak = self.high / by, self.peak / by
        self.shares, self.split, self.lows, self.gap = self.shares * by, day, [], None
        self.stops, self.limits = tuple((x / by, n * by) for x, n in self.stops), ()
        self.doubt = self.r.choice((0, 5))

    def acts(self) -> None:
        r = self.r
        if r.random() > 0.1:  #: one in ten is still to sell as he is looked at
            sold = sum((n for x, n in self.stops if x >= self.price), D(0))
            self.shares = max(self.shares - sold, D(0))
            self.stops = tuple(x for x in self.stops if x[0] < self.price)
        if r.random() < 0.02 and not self.limits:  #: he asks for a sale at a limit of his own
            self.limits = ((self.price * 2, self.shares * D("0.4")),)
        more = self.shares * D(r.choice(("0.2", "1", "3")))
        knew = self.mind.stop if self.mind and self.mind.stop else self.price * 2
        close = knew < self.price < knew * (1 + STEP) and r.random() < 0.3
        self.falls = 3 if close else self.falls  #: he buys just over it, and it falls through
        if self.shares and (close or r.random() < 0.03):
            self.cost = (self.shares * self.cost + more * self.price) / (self.shares + more)
            self.shares, self.peak, self.bought = (
                self.shares + more,
                D(0),
                int(self.mind is not None),
            )
        self.stops = () if r.random() < 0.02 else self.stops
        if self.phone and r.random() < self.obeys:
            self.obeyed(self.phone.order, r)

    def obeyed(self, o: Order, r: random.Random) -> None:
        if o.cancel and self.stops or o.limits:
            self.stops, self.limits = (), ()
            if r.random() < 0.5:  #: half way: cancelled, and nothing done yet
                return
        if o.kind in SELLS and not self.stops:
            part = o.shares * D(r.choice(("1", "1", "0.4")))  #: by hand, at times in two parts
            self.shares -= min(part, self.shares)
            if r.random() < 0.5:  #: half way: sold, and no new stop yet
                return
        level = o.level if o.level and o.level < self.price else None
        if level and self.shares:
            kept = tuple(x for x in self.stops if x[0] >= level)
            left = self.shares - sum((n for _, n in kept), D(0))
            self.stops = (*kept, (level, left)) if left > 0 else kept

    def look(self, at: datetime) -> One:
        held = Holding("X", "TST", self.shares, self.cost, FIRST, self.unit)
        since, stop = (self.mind.since, self.mind.stop) if self.mind else (None, None)
        lows = [x for x in self.lows if stop and since and x[0] > since and x[1] <= stop]
        low = min(lows, key=lambda x: x[1]) if lows else None
        read = self.stops if self.reads and self.r.random() > 0.05 else None
        missing = () if self.dip else (("dip", "normal dip not known: 3 sessions held"),)
        doubt = "the price went to 1.6 times its last" if self.doubt else ""
        day = at.date() - timedelta(max(at.weekday() - 4, 0))  #: a weekend is its Friday
        seen = Seen(at, day, held, self.price, read, self.plan(held, day), self.dip, self.gap,
                    missing, doubt, self.split, low, None, self.limits if read else ())  # fmt: skip
        return t212_one.decide(seen, self.mind)


def _check(one: One, life: Life) -> None:
    """Every promise, at one look, before its message goes."""
    s, o, was, phone, now = one.seen, one.order, one.was, life.phone, one.mind
    words, below = utter(one), "\n".join([*(w for _, w in one.events), *one.troubles.values()])
    assert words.startswith(o.kind.value) and sum(k.value in words for k in Kind) == 1
    assert not SAID.search(below), below  #: and none among the facts
    assert not re.search(r"£0\.0+(?!\d)|\b0\.0+p", words + below), words + below
    assert o.kind is not Kind.ALL or WITHDRAWN not in below
    assert "NOTHING" not in words or now.stop and "NO STOP" not in below, words + below
    _stops_named(one)
    _followed(one, words)
    if was and was.stop and s.price > was.stop and was.split == now.split:
        assert now.stop and now.stop >= was.stop  #: no buy takes away a stop he knows
    assert one.news or phone and set(one.troubles) <= set(phone.troubles)  #: nothing in silence
    assert not (isinstance(s.plan, str) and was and was.blind) or one.troubles
    if now.out and not (was and was.out) and phone:  #: told him before it was hit
        assert phone.mind.stop == now.stop and s.price < (now.stop or 0) * (1 + STEP)
    for words in [w for when, w in one.events if when == s.at and "its stop being" in w]:
        assert phone and shown(phone.mind.stop or D(0), s.held.unit) in words  #: the one he had
    _due(one, life)
    _follows(one, phone)
    if phone:
        _not_undone(one, phone)
        if not one.news:
            _still_true(one, phone)


def _stops_named(one: One) -> None:
    """Never a lower stop than his own."""
    s, o = one.seen, one.order
    own = max((at for at, _ in s.stops or () if at < s.price), default=D(0))
    if o.kind is Kind.SET:
        assert o.level and (s.stops is None or bare(s, o.level))
    elif o.kind in SELLS[1:]:
        assert (o.level or 0) >= own
        assert o.kind is Kind.HALF or (o.kind is Kind.THIRD) == (o.shares <= one.mind.base / 2)


def _followed(one: One, words: str) -> None:
    """THE APP: it takes no order on a share that a pending stop or limit holds. Each step of the
    words is done as it stands there; the app never refuses, and the end is what was decided."""
    s, o = one.seen, one.order
    if o.kind in (Kind.LOOK, Kind.NOTHING):
        return
    limits = " and ".join(shown(at, s.held.unit) for at in o.limits)
    assert not limits or f"If the app refuses, cancel your order to sell at {limits}," in words
    held, sold, near = s.held.shares, D(0), D("0.0002")
    stops = [] if s.stops is None else list(s.stops)
    waits = D(0) if o.limits else sum((n for _, n in s.limits), D(0))
    assert s.stops is not None or "cancel any stop order" in words or "cancel the old one" in words
    first = "look in the app" in words
    assert first or o.kind is Kind.SET or not any(at >= s.price for at, _ in stops)
    head, *steps = re.split(r"; \d\) |: 1\) |: (?=sell|set|cancel)", words.split(". If the app")[0])
    for step in steps if o.kind in SELLS or len(steps) > 1 else ["set the new one"]:
        free = held - sold - sum((n for _, n in stops), D(0)) - waits
        if step.startswith("look in the app") or "cancel any stop order" in step:
            pass  #: what it finds there is nothing sold; stops unread are none here
        elif "cancel" in step:
            gone = set(re.split(r" and ", step.split(" at ")[1]))
            assert gone <= {shown(at, s.held.unit) for at, _ in stops}, words
            stops = [x for x in stops if shown(x[0], s.held.unit) not in gone]
        elif "set " in step:
            n = o.shares if "new one" in step else D(_number(r"the ([\d.]+) share", step))
            assert n <= free + near and (o.level is None or shown(o.level, s.held.unit) in words)
            stops.append((o.level or s.price, n))
        elif "sell" in step:
            n = held if o.kind is Kind.ALL else D(_number(r"(?:sell|up to) ([\d.]+) share", step))
            assert n <= free + near, words
            sold += n
    assert abs(sold - (o.shares if o.kind in SELLS else 0)) <= near, words
    safe = sum((n for at, n in stops if at * (1 + STEP) > (o.level or 0)), D(0))
    assert o.kind is Kind.SET and s.stops is None or safe >= (held - sold) * D("0.99") - near, words
    part = D(_number(r"([\d.]+) of your", head)) if "of your" in head else held
    assert abs(part - o.shares) <= near, words


def _number(what: str, step: str) -> str:
    """The shares a step names; under a ten-thousandth none is written."""
    found = re.search(what, step)
    assert found or "under 0.0001" in step, step
    return found[1] if found else "0"


def _due(one: One, life: Life) -> None:
    """What his rules ask for at this look, worked out here a second time, by another road."""
    s, o, was, now = one.seen, one.order, one.was, one.mind
    if s.doubt:
        assert o.kind is Kind.LOOK
        return
    paid = s.held.shares * s.held.cost
    kept = was and (was.split != now.split or s.held.cost == was.cost)  #: a split, or no buy
    ends = was and kept and was.ended and paid <= was.shares * was.cost * D("1.0001")
    assert o.kind is Kind.ALL or not (now.stop and s.price <= now.stop or ends)
    if s.gap and was and s.gap.day == s.day and max(was.gap or FIRST, was.past or FIRST) < s.day:
        assert o.kind in (Kind.ALL, Kind.HALF) or s.held.shares <= now.start * D("0.52")
    if o.kind in SELLS and s.stops is not None:  #: a stop covers what is to go, or it does not
        covered = sum((n for _, n in (*s.stops, *s.limits)), D(0)) + o.shares > s.held.shares
        assert bool(o.cancel) == (covered and bool(s.stops)) and bool(o.limits) == bool(s.limits)
    told = now.order.kind if now.order else None
    assert told is o.kind or s.stops is None and {told, o.kind} == {Kind.SET, Kind.NOTHING}
    if not now.trails and not isinstance(s.plan, str):
        _agreed(one, life, s.plan)


def _agreed(one: One, life: Life, plan: Plan) -> None:
    """The agreed stop by another road: from the life's own prices, not from what was remembered."""
    s, was, now = one.seen, one.was, one.mind
    top = max(life.peak, D(0) if life.bought else life.high)  #: a high from before a buy is gone
    hits = sum(top >= tp for tp in plan.tps)
    raw = max(life.swing(), (life.first, life.cost, *plan.tps)[hits])
    level = tick(raw, s.held.unit) or D(0)
    low = tick(life.swing(), s.held.unit) or D(0)  #: without the lift of the take-profits
    if not (now.out or now.ended):
        room = raw * (1 + STEP) <= s.price
        assert not room or (now.stop or 0) * (1 + STEP) >= level
    lift = tick((D(0), life.cost, *plan.tps)[hits], s.held.unit) if hits else None
    if not (now.out or now.ended):
        assert now.stop in (level, was and was.stop) or not room and now.stop in (None, low, lift)
        assert now.stop or low * (1 + STEP) > s.price  #: a stop that can be watched is
    if lift and was and was.stop and now.stop and not (now.out or now.ended or one.anew):
        assert now.stop >= lift or lift * (1 + STEP) > s.price  #: however little it lifts
    if was and was.stop and now.stop and now.stop > was.stop and not one.anew:
        assert was.stop * (1 + STEP) <= now.stop or was.stop < (lift or 0) <= now.stop
        assert now.stop <= s.price / (1 + STEP)


def _follows(one: One, phone: One | None) -> None:
    """Once told that the stop follows the price up, it does, or he is told that it ends."""
    s, was, now = one.seen, one.was, one.mind
    if s.doubt or was is None or now.out or now.ended:
        return
    if phone and phone.mind.trails and phone.mind.split == now.split:
        assert now.trails or any("no longer trails" in w for _, w in one.events)
    if now.trails and now.stop and now.dip and now.high > was.top:
        trail = tick(now.high * (1 - now.dip), s.held.unit) or D(0)
        assert trail * (1 + STEP) > s.price or now.stop * (1 + STEP) > trail
    assert not (now.trails and was.trails and was.top == now.high) or now.stop == was.stop


def _not_undone(one: One, phone: One) -> None:
    """Within 1 per cent, with nothing done by him and no new fact, nothing told is taken back."""
    s, was, o, p = one.seen, phone.seen, one.order, phone.order
    same = all(getattr(s, x) == getattr(was, x) for x in ("held", "stops", "day", "gap", "doubt"))
    if same and type(s.plan) is type(was.plan) and abs(s.price / was.price - 1) < STEP:
        assert p.kind in (Kind.SET, Kind.LOOK) or [*Kind].index(o.kind) <= [*Kind].index(p.kind)
        done = one.was is None or one.was.order != p  #: he had done it, and undid it
        assert done or p.level is None or o.level is None or o.level >= p.level, (p, o)
    asked = one.was is not None and one.was.ask  #: he is in the middle of a sale
    if asked and p.kind in SELLS[1:] and s.stops == () and (p.level or s.price) < s.price:
        assert o.kind is not Kind.NOTHING and (o.kind is not Kind.LOOK or s.doubt), (p, o)
    if p.kind in SELLS and o.kind is Kind.NOTHING and s.held == was.held:
        assert one.events or s.doubt  #: a call to sell never ends in silence
    if o.kind is p.kind and p.cancel and not (o.cancel is None or o.cancel or o.limits):
        #: Half way: the step left is named.
        assert one.news and "cancel" not in utter(one).split("sell ")[0]


def _still_true(one: One, phone: One) -> None:  #: with no word, the last still holds
    o, p, unread = one.order, phone.order, one.seen.stops is None
    assert phone.mind.stop == one.mind.stop
    assert o.kind not in SELLS or (p.kind, p.shares) == (o.kind, o.shares)
    assert o.kind is not Kind.SET or unread or (p.kind, p.level) == (o.kind, o.level)
    assert o.kind is not Kind.NOTHING or p.kind in (Kind.SET, Kind.NOTHING)
    assert o.kind is not Kind.LOOK or p == o


def _lived(seed: int) -> set[str]:
    life = Life(random.Random(seed))  # noqa: S311 - made-up lives, no secret
    met = set[str]()
    for day in range(DAYS):
        for slot in range(life.r.choice((1, 8, 12))):  #: some days have one look
            at = datetime(2026, 12, 2 + day, 8, 3, tzinfo=UTC) + timedelta(minutes=3 * slot)
            if at.weekday() < 5:
                life.moves(at, slot == 0 and day > 0)
            life.acts()
            if life.shares <= 0:
                return met | {"gone"}
            met |= {"missed"} if day and life.r.random() < 0.05 else _looked(life, at)
    return met | ({"split"} if life.split else set())


def _looked(life: Life, at: datetime) -> set[str]:
    one = life.look(at)
    if not one.seen.doubt and not isinstance(one.seen.plan, str):
        life.peak = max(life.peak, life.price)
    _check(one, life)
    delivered = life.r.random() >= life.lost
    life.mind = one.after(delivered or not one.news)
    if one.news and not delivered:
        life.owed += [w for when, w in one.events if when == at and w[:10] not in PASSING]
        return {"lost"}
    if one.news:  #: what was late is told, in order of time
        assert not set(life.owed) - {w for _, w in one.events}
        assert list(one.events) == sorted(one.events, key=lambda e: e[0])
        life.owed, life.phone = [], one
    return {one.order.kind.value, "split doubt"} if one.seen.doubt else {one.order.kind.value}


def test_in_random_lives_every_promise_holds_at_every_look() -> None:
    met = dict[str, int]()
    for seed in range(LIVES):
        met |= {what: met.get(what, 0) + 1 for what in _lived(seed)}
    assert set(met) == {*(k.value for k in Kind), "gone", "missed", "lost", "split doubt", "split"}
    assert min(met.values()) > LIVES // 100, met
