"""t212_one - THE ONE INSTRUCTION FOR A HOLDING OF HIS (his 20 to 22 Dec 2026). `decide` takes the
holding's whole state at a look (`Seen`) and what the look before left (`Mind`), and gives ONE
`Order` from the closed list of `Kind`, the facts that stand below it and the mind the next look
starts from. No other place in the desk may word an instruction to him: `utter` alone does.

ONE STOP COUNTS: the agreed one of desk.t212_track, or after a gap up a trailing one, a normal dip
under the highest price since. It is known only once a message with it was DELIVERED, and begins and
rises only to a level 1% under the price (but for the very first look), by 1% or more. A buy never
takes it away (22 Dec): only a split, or a buy at it or under it, begins it anew, and highs from
before a buy then lift nothing. A sale asked for stands until it is made, a half or a third for its
own day only. A take-profit reached lifts the stop by however little, and a stop of his under that
level covers nothing. The desk never asks him to lower a stop. No broker, clock or file is asked
here."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import ROUND_DOWN, Decimal
from enum import Enum

from desk import venues
from desk.strategy_parts import ZERO
from desk.t212_dip import Gap
from desk.t212_track import Holding, Plan, shown

PER_CENT = Decimal("0.01")  #: a level moves, a call ends and a part counts in steps of 1%
WITHDRAWN = "BACK OVER ITS STOP"
FOLLOWS = (
    "Its stop now follows the price up, one normal dip under the highest since the gap up, and its"
    " take-profits no longer count"
)
SAME_COST = Decimal("0.0005")  #: a cost that moved by more was moved by a buy


class Kind(Enum):
    """THE CLOSED LIST of what he may be told to do, the most urgent first."""

    ALL = "SELL ALL"
    TWO = "SELL TWO THIRDS"
    HALF = "SELL HALF"
    THIRD = "SELL A THIRD"
    SET = "SET STOP TO"
    LOOK = "LOOK IN THE APP"
    NOTHING = "NOTHING"


@dataclass(frozen=True)
class Order:
    """The one instruction: how many shares, the level of a stop to set, why, and the levels of his
    own pending stops to be cancelled first (his 22 Dec: Trading 212 sells no share that a pending
    stop covers), None when they cannot be read; and of his pending sales at a limit, which may hold
    the shares it needs."""

    kind: Kind
    shares: Decimal = ZERO
    level: Decimal | None = None
    why: str = ""
    cancel: tuple[Decimal, ...] | None = ()
    limits: tuple[Decimal, ...] = ()


@dataclass(frozen=True)
class Ask:
    """A half or a third asked for: the shares it leaves, those it was reckoned on, the last session
    it stands in, and whether it reached him."""

    kind: Kind
    leaves: Decimal
    base: Decimal
    day: date
    told: bool = False


@dataclass(frozen=True)
class Hit:
    """The price that reached a take-profit: of a look at its moment, or a daily bar's high."""

    price: Decimal
    day: date
    at: datetime | None = None  #: None: the high of that day's bar


@dataclass(frozen=True)
class Seen:
    """A holding's whole state at one look; prices in the store's units."""

    at: datetime
    day: date  #: the London session he is in: a new one begins at 07:40 UK
    held: Holding
    price: Decimal
    stops: tuple[tuple[Decimal, Decimal], ...] | None  #: his pending (level, shares); None: unread
    plan: Plan | str  #: the agreed plan, or why there is none
    dip: Decimal | None = None
    gap: Gap | None = None
    missing: tuple[tuple[str, str], ...] = ()  #: what could not be measured: its name, and why
    doubt: str = ""  #: why a jump may be a share split: then no instruction is given
    split: date | None = None  #: the day of the last split known: another begins all levels anew
    low: tuple[datetime, Decimal] | None = None  #: a bar at the stop told since `Mind.to`
    until: date | None = None  #: the last session of a sale asked for now, `day` unless it is shut
    limits: tuple[tuple[Decimal, Decimal], ...] = ()  #: his pending sales at a limit, likewise


@dataclass(frozen=True)
class Mind:
    """What the next look must know of this one."""

    day: date
    shares: Decimal
    cost: Decimal
    start: Decimal  #: the shares held as the day began
    sure: bool = False  #: a look before that day's saw them
    split: date | None = None
    dip: Decimal | None = None  #: the last normal dip measured
    gap: date | None = None  #: the last gap up taken up
    past: date | None = None  #: a gap up before a buy at the stop or under it: done with
    high: Decimal = ZERO  #: the highest price since the gap
    top: Decimal = ZERO  #: the high the trailing stop was last worked out at
    trails: bool = False
    stop: Decimal | None = None  #: THE ONE STOP, as he was told it
    since: datetime | None = None  #: when he was told it
    to: datetime | None = None  #: bars before this were looked at for a touch of it
    out: bool = False  #: the price fell to it, and is not yet PER_CENT over it again
    sold: Decimal = ZERO  #: the price as he was last told to sell all at it
    bought: bool = False  #: he bought more: the highs the plan counts may be from before it
    taken: int | None = None  #: the take-profits reached; None: not yet looked at
    base: Decimal = ZERO  #: the shares held at the first one, that a third is reckoned on
    ended: bool = False  #: the third take-profit was reached: the rest is to go
    ask: Ask | None = None
    hit: Hit | None = None  #: what reached the last of `taken`; with none it does not stand
    order: Order | None = None  #: the last instruction he was told
    marks: tuple[str, ...] = ()  #: the standing troubles he was told of
    own: Decimal | None = None  #: his own highest stop when last looked at, and
    near: bool = False  #: whether it was then nearer than a normal dip, and over the one stop
    keep: Decimal | None = None  #: his own last level, for what a sale in part will leave
    blind: bool = False  #: his plan could not be worked out at the last look
    owed: tuple[tuple[datetime, str], ...] = ()  #: what happened and did not reach his phone
    doubt: str = ""  #: why no instruction is given: the rest then stays as it was


@dataclass(frozen=True)
class One:
    """What a look decides for a holding: the one order, what happened, what stands, the minds."""

    seen: Seen
    order: Order
    news: bool  #: whether he is to be told now
    events: tuple[tuple[datetime, str], ...]
    troubles: dict[str, str]
    mind: Mind  #: once this is delivered, or need not be
    was: Mind | None

    def after(self, delivered: bool) -> Mind:
        """The mind to keep: a level, an order or a trouble that did not reach him is not known to
        him, and what happened is owed."""
        now = self.mind
        if delivered:
            if now.ask is not None and self.order.kind in (Kind.TWO, Kind.HALF, Kind.THIRD):
                now = replace(now, ask=replace(now.ask, told=True))
            return replace(now, owed=())
        #: What a buy, a split or the first look began anew is begun anew again.
        w = self.was or Mind(now.day, now.shares, now.cost, now.start)
        same = self.was is not None and w.split == now.split and not self.anew
        #: He still holds a call to sell all: it ends only when its end reaches him.
        holds = same and w.out and w.order is not None and w.order.kind is Kind.ALL
        return replace(
            now,
            out=now.out or holds,
            stop=w.stop if same else None,
            since=w.since,
            sold=w.sold if now.out or holds else ZERO,
            top=w.top if same else ZERO,
            trails=w.trails and same,
            order=w.order,
            marks=w.marks,
            own=w.own,
            near=w.near,
            owed=tuple(
                e for e in self.events if e[1] != FOLLOWS and not (holds and WITHDRAWN in e[1])
            ),
        )

    @property
    def anew(self) -> bool:
        """A buy with the price at his stop, or under it, ended the stop he knew."""
        w, now = self.was, self.mind
        over = w is not None and w.stop is not None and self.seen.price > w.stop
        return w is not None and _bought(w, now.shares, now.cost) and not over


def _bought(was: Mind, shares: Decimal, cost: Decimal) -> bool:
    return shares > was.shares or abs(cost - was.cost) > was.cost * SAME_COST


def tick(level: Decimal, unit: str) -> Decimal | None:
    """A level cut down to what Trading 212 takes, so what he types is what is watched; None when
    nothing is left of it."""
    fine = unit == "GBX" or level < 1
    cut = level.quantize(Decimal("0.0001" if fine else "0.01"), ROUND_DOWN)
    return cut if cut > 0 else None


def reached(plan: Plan, price: Decimal, now: Mind) -> int:
    """How many of its take-profits it has reached: by the price now, at a look before, or, unless
    he has bought since, by the highs the plan counts."""
    before = 0 if now.bought else plan.reached
    return max(before, now.taken or 0, sum(price >= tp for tp in plan.tps))


def _lifted(s: Seen, now: Mind) -> Decimal:
    """The level the take-profits reached lift its stop to: what he paid at the first, then the
    take-profit before each; zero with none reached. With no plan the first alone is known."""
    plan, cost = s.plan, s.held.cost
    if isinstance(plan, str):
        return tick(cost, s.held.unit) or ZERO if now.taken else ZERO
    lift = (ZERO, cost, plan.tps[0], plan.tps[1])[reached(plan, s.price, now)]
    return tick(lift, s.held.unit) or ZERO


def _floor(s: Seen, now: Mind, goal: Decimal) -> Decimal:
    """The level under which a stop of his covers nothing: the lift, once the level asked for is at
    it or over it."""
    lift = _lifted(s, now)
    return lift if lift <= goal else ZERO


def covers(at: Decimal, goal: Decimal, floor: Decimal) -> bool:
    """Whether a stop of his stands for a level: within PER_CENT of it or above, and not under the
    floor."""
    return at * (1 + PER_CENT) > goal and at >= floor


def bare(s: Seen, stop: Decimal, floor: Decimal = ZERO) -> Decimal:
    """The shares no pending stop of his covers at a level."""
    covered = sum((n for at, n in s.stops or () if covers(at, stop, floor)), ZERO)
    left = s.held.shares - covered
    return left if left > PER_CENT * s.held.shares else ZERO


class _Look:
    """One look being worked out: each step moves `now` on and notes what happened."""

    def __init__(self, s: Seen, was: Mind | None, owed: tuple[tuple[datetime, str], ...]) -> None:
        self.s, self.unit, self.events, self.first = s, s.held.unit, list(owed), was is None
        self.now = self._begun(was)

    def worked(self) -> tuple[Mind, Order, list[tuple[datetime, str]]]:
        """The look worked out, step by step: the mind, the one instruction, what happened."""
        for step in (
            self.proved,
            self.gapped,
            self.hit,
            self.levelled,
            self.asked,
            self.targets,
            self.kept,
        ):
            step()
        order = self.order()
        if order.kind is Kind.ALL:  #: no word of a call that ended beside one that stands
            self.events = [one for one in self.events if WITHDRAWN not in one[1]]
        return self.now, order, self.events

    def note(self, words: str) -> None:
        self.events.append((self.s.at, words))

    def _begun(self, was: Mind | None) -> Mind:
        """The mind this look starts from: his fills, and what a buy, a split or a day ends."""
        s, h = self.s, self.s.held
        new = Mind(s.day, h.shares, h.cost, h.shares, split=s.split, dip=s.dip, to=s.at)
        has = f"{count(h.shares)} at {shown(h.cost, self.unit)}"
        if was is None:
            self.note(f"Held: {has}")
            return new
        if s.split != was.split:
            self.note(f"A share split: held now {has}, and every level is worked out anew")
            return _split(was, s)
        start = was.start if was.day == s.day else was.shares
        now = replace(was, day=s.day, shares=h.shares, cost=h.cost, start=start, owed=(), doubt="")
        now = replace(now, sure=was.sure or was.day != s.day, dip=s.dip or was.dip)
        if h.shares != was.shares:
            self.note(f"Held now: {has}; {count(was.shares)} before")
        return self._rebought(now) if _bought(was, h.shares, h.cost) else now

    def _rebought(self, now: Mind) -> Mind:
        """A buy begins the take-profits anew. It never takes away a stop he knows (22 Dec): only
        one with the price at it or under it does."""
        now = _plan_anew(now)
        if now.stop is not None and self.s.price > now.stop:
            return now
        if now.trails:
            self.note("Bought with the price at its trailing stop: it no longer trails")
        if now.gap is not None:  #: trailing or not yet: its high is from before the buy
            now = replace(now, past=now.gap, gap=None)
        return replace(now, stop=None, out=False, sold=ZERO, trails=False, top=ZERO)

    def proved(self) -> None:
        """A count kept with no price behind it (RB-1147) is worked out again from the prices; what
        was asked for on a level none reached is withdrawn. With no plan it cannot be told."""
        s, now, plan = self.s, self.now, self.s.plan
        if not now.taken or now.hit or isinstance(plan, str):
            return
        n = min(reached(plan, s.price, replace(now, taken=None)), now.taken)
        if n < now.taken:
            ask, ended = now.ask, now.ended and n == len(plan.tps)
            part = ask is not None and ask.kind is not Kind.HALF
            if part or now.ended and not ended:  #: a part, or all of it, was asked for
                self.note(
                    "A sale was asked for with no price at its take-profit: that is put right"
                )
            else:
                self.note(f"Take-profit {now.taken} was counted with no price at it: put right")
            if ask is not None and part:
                least = ask.base * (3 - n) / 3
                leaves = max(ask.leaves, least)
                kind = _kind_of(s.held.shares - leaves, ask.base)
                ask = replace(ask, kind=kind, leaves=leaves) if n else None
            now = replace(now, taken=n, ask=ask, ended=ended)  #: the base stays: he may have sold
            if self.now.ended and n:
                now = self._still_due(now, n)
        self.now = replace(now, hit=self._proof(n))

    def _still_due(self, now: Mind, n: int) -> Mind:
        """All was to go, and only `n` take-profits are proved: their thirds are still to be
        sold, where he still holds them."""
        s = self.s
        base = now.base or s.held.shares
        leaves = base * (3 - n) / 3
        if s.held.shares <= leaves + PER_CENT * base:
            return now
        by = self._by(self._proof(n))
        self.note(f"It did reach take-profit {n}{by}: that sale stands")
        kind = _kind_of(s.held.shares - leaves, base)
        return replace(now, base=base, ask=Ask(kind, leaves, base, s.until or s.day))

    def _proof(self, n: int) -> Hit | None:
        """What reached the n-th take-profit: the price of this look, else a bar since the buy."""
        s, plan = self.s, self.s.plan
        if not n or isinstance(plan, str):
            return None
        if s.price >= plan.tps[n - 1]:
            return Hit(s.price, s.at.date(), s.at)
        return Hit(*plan.hits[n - 1]) if len(plan.hits) >= n else None

    def _by(self, hit: Hit | None) -> str:
        """The words of what reached a take-profit."""
        if hit is None:
            return ""
        if hit.at is None:
            return f": the high of {hit.day:%a %d %b} was {shown(hit.price, self.unit)}"
        return f": the price was {shown(hit.price, self.unit)} at {clock(hit.at)} UK"

    def gapped(self) -> None:
        """A newer gap up taken up: half is asked for on its own day, once."""
        s, now, gap = self.s, self.now, self.s.gap
        if gap is not None and gap.day > (now.gap or now.past or date.min):
            up = gap.open / gap.close - 1
            self.note(
                f"GAP UP: it opened {shown(gap.open, self.unit)} on {gap.day:%a %d %b}, {up:.1%}"
                f" over its last close {shown(gap.close, self.unit)}"
            )
            now = replace(now, gap=gap.day, high=ZERO)
            base = max(now.start, s.held.shares)
            #: At the very first look he may have sold already: the fact alone is told.
            if gap.day == s.day and not self.first and not now.ended:
                now = replace(now, ask=Ask(Kind.HALF, base / 2, base, s.until or s.day))
        if now.gap is not None:
            seen = gap.high if gap is not None and gap.day == now.gap else ZERO
            now = replace(now, high=max(now.high, seen, s.price))
        self.now = now

    def _agreed(self) -> Decimal | None:
        """The agreed stop with the lift of the take-profits reached: the first to the buy, the
        second to the first, the third to the second (his 20 Dec). Once he was told something, the
        stop without the lift counts while the lift is over the price."""
        s, plan = self.s, self.s.plan
        if isinstance(plan, str):
            return None
        lift = _lifted(s, self.now)
        if self.now.order and lift * (1 + PER_CENT) > s.price:
            lift = ZERO
        return tick(max(plan.swing, lift), self.unit)

    def levelled(self) -> None:
        """THE ONE STOP: raised by 1% or more, or by any amount when a take-profit lifts it, to a
        level 1% under the price; after a gap up it trails, and only a new high raises it."""
        s, now, stop = self.s, self.now, self.now.stop
        if stop is None:
            self._begin()
            return
        if now.out or now.ended:
            return
        trail, room = self._trail()
        to = self._agreed() if trail is None else trail if now.high > now.top else None
        if trail is not None and not now.trails:
            self.note(FOLLOWS)
        now = replace(now, trails=trail is not None, top=now.high if room else now.top)
        lift = _lifted(s, now) if trail is None else ZERO
        cap = s.price / (1 + PER_CENT)
        if to is not None and to > cap and stop < lift <= cap:
            to = lift  #: the daily stop is too near the price: the take-profit's lift still counts
        due = to is not None and (stop * (1 + PER_CENT) <= to or stop < lift <= to)
        if to is not None and due and to <= cap:
            now = replace(now, stop=to)
        self.now = now

    def _begin(self) -> None:
        """The first stop of a holding, or the first after a buy or a split. At the very first look
        alone may the price be under it already: a level he never heard is no call to sell."""
        s, now, agreed = self.s, self.now, self._agreed()
        trail, room = self._trail()
        if now.order and agreed is not None and agreed * (1 + PER_CENT) > s.price:
            agreed = None
        to = trail if room else agreed
        out = to is not None and s.price <= to
        if to is not None and out and not any("AT ITS" in w for _, w in self.events):
            at = shown(to, self.unit)
            self.note(f"AT ITS STOP: {at}, with the price {shown(s.price, self.unit)}")
        trails = to is not None and trail is not None
        if trails:
            self.note(FOLLOWS)
        self.now = replace(now, stop=to, out=out, top=now.high if room else ZERO, trails=trails)

    def _trail(self) -> tuple[Decimal | None, bool]:
        """The trailing stop, and whether there is room for it under the price; None with no gap up
        or no normal dip known."""
        now = self.now
        if now.gap is None or now.dip is None:
            return None, False
        trail = tick(now.high * (1 - now.dip), self.unit)
        return trail, trail is not None and trail * (1 + PER_CENT) <= self.s.price

    def hit(self) -> None:
        """Whether the price is at the stop, or touched it and is not PER_CENT over it again."""
        s, now, stop = self.s, self.now, self.now.stop
        if stop is None:
            return
        over = s.price >= max(stop, now.sold) * (1 + PER_CENT)
        at, price = shown(stop, self.unit), shown(s.price, self.unit)
        out = not over if now.out else s.price <= stop or s.low is not None and not over
        if now.out and over:
            self.note(f"{WITHDRAWN} {at}: the call at that stop no longer stands")
        elif s.low is not None and not now.out:
            low = shown(s.low[1], self.unit)
            back = "" if out else f", and came back to {price}: a stop there would have sold"
            self.note(f"At {clock(s.low[0])} UK it fell to {low}, its stop being {at}{back}")
        elif out and not now.out:
            self.note(f"AT ITS STOP: {at}, with the price {price}")
        to = s.at if now.out else max(now.to or s.low[0], s.low[0]) if s.low else now.to
        sold = now.sold if out else ZERO
        self.now = replace(now, out=out, to=to, sold=sold)

    def targets(self) -> None:
        """The take-profits of the agreed plan, each called once, none while the stop trails: a
        third at the first and the second, the rest at the third (his 20 Dec)."""
        s, now, plan = self.s, self.now, self.s.plan
        if isinstance(plan, str) or now.trails:
            return
        hits, was = reached(plan, s.price, now), now.taken
        hit = self._proof(max(hits, was or 0)) or now.hit
        if was is None:  #: reached before the desk followed it, or before he bought: no sale
            was = hits
            if hits and not now.bought:
                nth = ("first", "second", "third")[hits - 1]
                said = f"It passed its {nth} take-profit before the desk followed it"
                self.note(said + self._by(hit))
        now = replace(now, taken=max(hits, was), hit=hit)
        if hits > was:
            level = shown(plan.tps[hits - 1], self.unit)
            self.note(f"It reached take-profit {hits}, {level}{self._by(hit)}")
            half = now.ask is not None and now.ask.kind is Kind.HALF
            if hits == len(plan.tps):
                now = replace(now, ended=True, ask=None)
            elif not half:
                base, held = now.base or s.held.shares, s.held.shares
                left = min(now.ask.leaves, held) if now.ask else held
                #: never more than a third a take-profit, what he sold on a count since
                #: withdrawn counted in
                leaves = max(left - (hits - was) * base / 3, base * (3 - hits) / 3)
                kind = _kind_of(held - leaves, base)
                due: Ask | None = Ask(kind, leaves, base, s.until or s.day)
                if held <= leaves + PER_CENT * base:
                    due = None
                    self.note("That part is sold already: no more of it is asked")
                now = replace(now, base=base, ask=due)
        self.now = now

    def asked(self) -> None:
        """A half or a third asked for ends once it is sold, or when its day is over."""
        ask = self.now.ask
        if ask is None:
            return
        if self.s.held.shares <= ask.leaves + PER_CENT * ask.base:
            self.now = replace(self.now, ask=None)
        elif ask.day < self.s.day:
            part = {Kind.HALF: "half", Kind.TWO: "two thirds"}.get(ask.kind, "third")
            day = f"{ask.day:%a %d %b}"
            told = f"The {part} asked for was not sold by the close of {day}: that call lapses"
            lost = f"A {part} was due by the close of {day}; that did not reach you, and it lapses"
            self.note(told if ask.told else lost)
            self.now = replace(self.now, ask=None)

    def kept(self) -> None:
        """His own last level, kept from the moment a sale in part is asked for until what it left
        is under a stop again: he cancels that stop first, and it must not be forgotten."""
        s, now = self.s, self.now
        own = [at for at, _ in s.stops or () if at < s.price]
        if now.ask is not None:
            keep = max([*own, *(x for x in (now.keep, now.own) if x and x < s.price)], default=None)
        else:
            keep = now.keep if not s.stops and now.keep and now.keep < s.price else None
        self.now = replace(now, keep=keep)

    def order(self) -> Order:
        """THE ONE INSTRUCTION, the most urgent that stands."""
        s, now, held = self.s, self.now, self.s.held.shares
        if now.out or now.ended:
            why = "end" if now.ended else "stop"
            return Order(Kind.ALL, held, None, why, *self._cancel(held))
        goal = max((x for x in (now.stop, now.keep) if x), default=None)
        if now.ask is not None:  #: the rest goes back under his own stop where that is the higher
            part, kind = held - now.ask.leaves, now.ask.kind
            if kind is Kind.TWO and part <= now.ask.base / 2:  #: he sold a part of it by hand
                kind = Kind.THIRD
            return Order(kind, part, goal, "", *self._cancel(part))
        if goal is None or now.stop is None and s.stops != ():
            return Order(Kind.LOOK, why="none")
        if s.stops is None:
            return Order(Kind.SET, held, goal, "unread", None)
        floor = _floor(s, now, goal)
        left = bare(s, goal, floor)
        if not left:
            return Order(Kind.NOTHING)
        lower = tuple(sorted(at for at, _ in s.stops if not covers(at, goal, floor)))
        stays = sum((n for at, n in s.stops if covers(at, goal, floor)), ZERO)
        limits = self._limits() if stays + left + self._waiting() > held else ()
        return Order(Kind.SET, left, goal, "", lower, limits)

    def _waiting(self) -> Decimal:
        return sum((n for _, n in self.s.limits), ZERO)

    def _limits(self) -> tuple[Decimal, ...]:
        return tuple(sorted(at for at, _ in self.s.limits))

    def _cancel(self, part: Decimal) -> tuple[tuple[Decimal, ...] | None, tuple[Decimal, ...]]:
        """The levels of his pending stops when they cover shares he is to sell; and of his sales at
        a limit, for what they hold can neither be sold nor put under a stop."""
        s = self.s
        if s.stops is None:
            return None, ()
        covered = sum((n for _, n in s.stops), ZERO) + part + self._waiting()
        levels = tuple(sorted(at for at, _ in s.stops)) if covered > s.held.shares else ()
        return levels, self._limits()


def _kind_of(part: Decimal, base: Decimal) -> Kind:
    """A sale at a take-profit by its size: over half of what it was reckoned on is two thirds."""
    return Kind.TWO if part > base / 2 else Kind.THIRD


def _plan_anew(now: Mind) -> Mind:
    """The mind after a buy: a third asked for goes, half is half of what he holds now."""
    half = now.ask if now.ask and now.ask.kind is Kind.HALF else None
    if half and now.shares > half.base:
        half = replace(half, base=now.shares, leaves=now.shares / 2)
    return replace(now, ask=half, taken=None, hit=None, base=ZERO, ended=False, bought=True)


def _split(was: Mind, s: Seen) -> Mind:
    """The mind over a split: his stops and the one he was told go, and what is reckoned in shares
    or in highs is carried in the new unit, so that a sale asked for still stands."""
    h = s.held
    up = was.cost / h.cost if was.cost and h.cost else h.shares / was.shares
    ask = was.ask
    if ask is not None:
        ask = replace(ask, leaves=ask.leaves * up, base=ask.base * up)
    start = (was.start if was.day == s.day else was.shares) * up
    now = replace(was, day=s.day, shares=h.shares, cost=h.cost, start=start, split=s.split)
    now = replace(now, ask=ask, base=was.base * up, high=was.high / up, top=ZERO, to=s.at, owed=())
    now = replace(now, stop=None, out=False, sold=ZERO, trails=False, own=None, near=False)
    now = replace(now, keep=was.keep and tick(was.keep / up, h.unit))
    now = replace(now, hit=was.hit and replace(was.hit, price=was.hit.price / up))
    return _plan_anew(now) if h.shares > was.shares * up * (1 + PER_CENT) else now


def _troubles(s: Seen, now: Mind) -> dict[str, str]:
    """What is not known or not watched while it stands, by name: each is told when it begins."""
    known = shown(now.stop, s.held.unit) if now.stop else ""
    if s.doubt:
        kept = f" If it was no split, its stop is still {known}" if known else ""
        return {"doubt": f"NOT SURE: {s.doubt}. No signal of it comes until that is clear.{kept}"}
    out = {}
    #: One look with no plan is no news while its stop is known: a store may be locked for a moment.
    if isinstance(s.plan, str) and (now.blind or not known or not now.order):
        rest = f"Its stop is still {known}, and watched" if known else "NO STOP OF IT IS WATCHED"
        out["plan"] = f"NOT PLANNED: {s.plan}. {rest}; no take-profit is"
    for name, why in s.missing:
        if name != "dip" or now.dip is None:
            out[name] = why
    if now.stop is None and not isinstance(s.plan, str):
        out["over"] = (
            f"Its agreed stop {shown(s.plan.swing, s.held.unit)} is no use now: the price is under"
            " it or less than 1% over. NO STOP OF IT IS WATCHED until the price is clear of it"
        )
    if now.stop is None and now.keep is None and s.stops == ():
        out["bare"] = "You have no pending stop on it, and the desk knows no level for one"
    return out


def decide(s: Seen, was: Mind | None) -> One:
    """THE ONE INSTRUCTION for a holding at a look, whether he is to be told, and what the next look
    must know. The same answer fills his table: nothing else decides what he is told to do."""
    owed = was.owed if was else ()
    if was and s.held.since > max(was.day, was.to.date() if was.to else was.day):
        was = None  #: sold since, and bought again: a new holding, and only what is owed is old
    if s.doubt:  #: nothing is forgotten and nothing learnt until it ends, but for a split seen
        new = Mind(s.day, s.held.shares, s.held.cost, s.held.shares, split=s.split, to=s.at)
        now = new if was is None else was if was.split == s.split else _split(was, s)
        now = replace(now, doubt=s.doubt)
        order, events = Order(Kind.LOOK, why="doubt"), list(owed)
        if was and was.split != s.split:
            events.append((s.at, "A share split shows in your account: no level of it stands"))
    else:
        now, order, events = _Look(s, was, owed).worked()
    troubles, before = _troubles(s, now), was.marks if was else ()
    back = "Its signals are back"
    if {"doubt", "plan"} & set(before) - set(troubles) and back not in [w for _, w in events]:
        events.append((s.at, back))
    kept, news = _told(s, order, now, was)
    stop = was.stop if was else None
    own = max((level for level, _ in s.stops or ()), default=None)
    if own != now.own and s.stops is not None and not s.doubt:
        least = max((now.stop or ZERO) * (1 + PER_CENT), s.price * (1 - (now.dip or 1)))
        near = own is not None and now.dip is not None and least < own < s.price
        now, news = replace(now, own=own, near=near), news or near
    news = news or now.stop != stop or bool(events) or bool(set(troubles) - set(before))
    if now.stop != stop:
        now = replace(now, since=s.at, to=s.at)
    if news and now.out and not s.doubt:  #: in doubt he is not told to sell
        now = replace(now, sold=s.price)
    now = replace(now, order=kept, marks=tuple(troubles), blind=isinstance(s.plan, str))
    return One(s, order, news, tuple(events), troubles, now, was)


def _told(s: Seen, order: Order, now: Mind, was: Mind | None) -> tuple[Order, bool]:
    """The instruction he then has on his phone, and whether this one is news to him. It is not when
    his own stop now stands where he was told, nor when his stops have only become unread: that
    is told for the whole account."""
    told = was.order if was else None
    if told is None or order == told:
        return order, told is None
    rest = (Kind.SET, Kind.NOTHING)
    calm = told.kind in rest and order.kind in rest and was is not None and now.stop == was.stop
    if s.stops is None and (calm or order.kind is told.kind and order.shares == told.shares):
        return told, False
    return order, not (calm and order.kind is Kind.NOTHING)


def count(shares: Decimal) -> str:
    """A number of shares as he reads it: no more decimals than it has, four at most, cut down so
    that it is never more than he holds."""
    cut = shares.quantize(Decimal("0.0001"), ROUND_DOWN)
    text = f"{cut:f}".rstrip("0").rstrip(".") if cut else "under 0.0001"
    return f"{text} share{'' if text == '1' else 's'}"


def clock(moment: datetime) -> str:
    """A moment as he reads it, on the UK clock."""
    return f"{venues.uk_time(moment):%a %d %b %H:%M}"


def utter(one: One) -> str:
    """The instruction, and what to do if a sale of his own at a limit holds the shares it needs:
    that Trading 212 then refuses is not known, so it is not said as known."""
    sale = " and ".join(shown(level, one.seen.held.unit) for level in one.order.limits)
    said = _uttered(one)
    if sale:
        said += f". If the app refuses, cancel your order to sell at {sale}, then try again"
    dip = one.mind.dip
    if one.mind.near and dip is not None:
        said += f". Your own stop is TOO TIGHT: a normal dip of this fund falls {dip:.1%}"
    return said


def _uttered(one: One) -> str:
    """THE ONLY WORDS OF AN INSTRUCTION in the desk: the order, on how many shares, and its steps in
    the app in turn. A stop to be cancelled comes first (his 22 Dec), but for one that should be
    selling by now: that is looked at before anything is cancelled."""
    s, o, unit = one.seen, one.order, one.seen.held.unit
    held = s.held.shares
    few = f"{count(o.shares).split(' share')[0]} of your {count(held)}"
    every = f"all {count(held)}" if held != 1 else "your 1 share"
    part = every if o.shares == held else few
    if o.kind is Kind.NOTHING:
        return "NOTHING to do"
    if o.kind is Kind.LOOK:
        why = "it may be a share split" if s.doubt else "the desk watches no stop for it"
        return f"{o.kind.value}: {why}"
    if o.cancel is None:
        first = ["cancel any stop order you have on it"]
    else:
        at = " and ".join(shown(level, unit) for level in o.cancel)
        first = [f"cancel your stop order at {at}"] if at else []
    if o.kind is Kind.SET and o.level is not None:
        head = f"{o.kind.value} {shown(o.level, unit)} on {part}"
        if o.cancel is None:
            return (
                f"{head}, unless yours is there or higher (the desk cannot read it): cancel the old"
                " one first, then set the new one at once"
            )
        return head + _steps([*first, "set the new one"] if first else [])
    return f"{o.kind.value}: {part}" + _steps(_part(one, first, _look_first(one)))


def _look_first(one: One) -> bool:
    """Whether a stop of his own should have sold by now, or be selling: then he looks in the app
    before he cancels or sells anything, or the same shares could be sold twice."""
    s, o = one.seen, one.order
    due = one.mind.stop if o.kind is Kind.ALL and one.mind.out else None
    if due and (s.stops is None or s.stops == () and one.was and one.was.own is not None):
        return True
    least = min(s.price, due or s.price, s.low[1] if s.low else s.price)
    return any(at >= least for at in _his_stops(one))


def _his_stops(one: One) -> list[Decimal]:
    """The levels of his own stops: those read now, and the highest of the look before, which may
    have sold and be read no more, until his shares show it."""
    levels, was = {at for at, _ in one.seen.stops or ()}, one.was
    alike = was is not None and was.split == one.seen.split  #: a level of the same unit
    if was and was.own and alike and one.seen.held.shares >= was.shares:
        levels.add(was.own)
    return sorted(levels)


def _part(one: One, first: list[str], look: bool) -> list[str]:
    """The steps of a sale, of a part or of all: his stops that hold its shares, the sale, then a
    stop for what is left where none stays: the shares under a lower one are free only once that is
    cancelled. Of several stops one may have sold and another still hold, so each is looked at."""
    s, o, unit = one.seen, one.order, one.seen.held.unit
    every = o.kind is Kind.ALL
    sold = ", less any you sold since the open" if o.kind is Kind.HALF and not one.mind.sure else ""
    sale = [*first, "sell them by hand" if every else f"sell {count(o.shares)}{sold}"]
    if look:
        sells = [at for at in _his_stops(one) if at >= s.price]
        at = " and ".join(shown(at, unit) for at in sells)
        own = f"your own stop{f' at {at}' if at and not every else ''}"
        if len(o.cancel or ()) > 1:
            levels = " and ".join(shown(level, unit) for level in o.cancel or ())
            first = [f"cancel your stop orders still there, of those at {levels}"]
        elif not o.cancel or o.cancel[0] in _his_stops(one)[-1:]:  #: the one looked at, or unread
            first = [f"if it has not, {step}" for step in first]
        rest = "is left" if every else f"it has not, up to {count(o.shares)}{sold}"
        head = f"look in the app: {own} may have sold them, or be selling them now"
        sale = [head, *first, f"sell by hand what {rest}"]
    left, goal = s.held.shares - o.shares, o.level or ZERO
    stays = () if first else tuple(s.stops or ())
    floor = _floor(s, one.mind, goal)
    good = sum((n for at, n in stays if covers(at, goal, floor)), ZERO)
    if left - good <= PER_CENT * s.held.shares:
        return sale
    low = " and ".join(shown(at, unit) for at, _ in sorted(stays) if not covers(at, goal, floor))
    what = f"the {count(left - good)} " + ("no stop then covers" if good else "left")
    higher = ", or where yours was if that is higher" if o.cancel is None and not look else ""
    new = f"set a new stop yourself for {what}: the desk knows no level for it"
    if o.level:
        new = f"set a new stop at {shown(o.level, unit)} for {what}{higher}"
    return [*sale, *([f"cancel your stop order at {low}"] if low else []), new]


def _steps(steps: list[str]) -> str:
    """What to do in the app, in turn: between a stop cancelled and the next nothing protects it."""
    if len(steps) < 2:
        return "".join(f": {step}" for step in steps)
    told = "; ".join(f"{i}) {step}" for i, step in enumerate(steps, 1))
    return f". Do these one after another, now: {told}"
