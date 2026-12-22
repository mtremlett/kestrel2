"""t212_one - THE ONE INSTRUCTION FOR A HOLDING OF HIS (his 20 to 22 Dec 2026). `decide` takes the
holding's whole state at a look (`Seen`) and what the look before left (`Mind`), and gives ONE
`Order` from the closed list of `Kind`, the facts that stand below it and the mind the next look
starts from. No other place in the desk may word an instruction to him: `utter` alone does.

ONE STOP COUNTS: the agreed one of desk.t212_track, or after a gap up a trailing one, a normal dip
under the highest price since. It is known only once a message with it was DELIVERED, rises by
STEP or more to a level STEP under the price, and only a buy or a split begins it anew. A sale asked
for stands until it is made; a half or a third is asked for on its own day only. The desk never
asks him to lower a stop. No broker, no clock and no file is asked here."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import ROUND_DOWN, Decimal
from enum import Enum

from desk import venues
from desk.strategy_parts import ZERO
from desk.t212_dip import Gap
from desk.t212_track import Holding, Plan, shown

STEP = Decimal("0.01")  #: a level moves, a call ends and a part counts in steps of 1%
BACK = "BACK OVER ITS STOP"
FOLLOWS = (
    "Its stop now follows the price up, one normal dip under the highest since the gap up, and its"
    " take-profits no longer count"
)
SAME_COST = Decimal("0.0005")  #: a cost that moved by more was moved by a buy


class Kind(Enum):
    """THE CLOSED LIST of what he may be told to do, the most urgent first."""

    ALL = "SELL ALL"
    HALF = "SELL HALF"
    THIRD = "SELL A THIRD"
    SET = "SET STOP TO"
    NOTHING = "NOTHING"


@dataclass(frozen=True)
class Order:
    """The one instruction: how many shares, the level of a stop to set, why, and the levels of his
    own pending stops to be cancelled first (his 22 Dec: Trading 212 sells no share that a pending
    stop covers), None when they cannot be read."""

    kind: Kind
    shares: Decimal = ZERO
    level: Decimal | None = None
    why: str = ""
    cancel: tuple[Decimal, ...] | None = ()


@dataclass(frozen=True)
class Ask:
    """A half or a third asked for: the shares it leaves, those it was reckoned on, its day."""

    kind: Kind
    leaves: Decimal
    base: Decimal
    day: date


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
    past: date | None = None  #: a gap up whose trail was hit and then bought into: done with
    high: Decimal = ZERO  #: the highest price since the gap
    top: Decimal = ZERO  #: the high the trailing stop was last worked out at
    trails: bool = False
    stop: Decimal | None = None  #: THE ONE STOP, as he was told it
    since: datetime | None = None  #: when he was told it
    to: datetime | None = None  #: bars before this were looked at for a touch of it
    out: bool = False  #: the price fell to it, and is not yet STEP over it again
    sold: Decimal = ZERO  #: the price as he was last told to sell all at it
    taken: int | None = None  #: the take-profits reached; None: not yet looked at
    base: Decimal = ZERO  #: the shares held at the first one, that a third is reckoned on
    ended: bool = False  #: the third take-profit was reached: the rest is to go
    ask: Ask | None = None
    order: Order | None = None  #: the last instruction he was told
    marks: tuple[str, ...] = ()  #: the standing troubles he was told of
    own: Decimal | None = None  #: his own highest stop when last looked at, and
    near: bool = (
        False  #: whether it was then nearer than a normal dip, and over the stop that counts
    )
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
        if delivered:
            return replace(self.mind, owed=())
        now = self.mind
        w = self.was or Mind(now.day, now.shares, now.cost, now.start)
        #: What a buy, a split or the first look began anew is begun anew again.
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
            owed=tuple(e for e in self.events if e[1] != FOLLOWS and not (holds and BACK in e[1])),
        )

    @property
    def anew(self) -> bool:
        """A buy, or a call to sell that he bought into, ended the stop he knew."""
        w, now = self.was, self.mind
        return w is not None and _bought(w, now.shares, now.cost) and not (w.trails and not w.out)


def _bought(was: Mind, shares: Decimal, cost: Decimal) -> bool:
    return shares > was.shares or abs(cost - was.cost) > was.cost * SAME_COST


def tick(level: Decimal, unit: str) -> Decimal | None:
    """A level cut down to what Trading 212 takes, so what he types is what is watched; None when
    nothing is left of it."""
    fine = unit == "GBX" or level < 1
    cut = level.quantize(Decimal("0.0001" if fine else "0.01"), ROUND_DOWN)
    return cut if cut > 0 else None


def reached(plan: Plan, price: Decimal) -> int:
    """How many of its take-profits it has reached, by today's price or the days before."""
    return max(plan.reached, sum(price >= tp for tp in plan.tps))


def bare(s: Seen, stop: Decimal) -> Decimal:
    """The shares no pending stop of his covers at a level, within STEP of it, or above."""
    covered = sum((n for at, n in s.stops or () if at * (1 + STEP) > stop), ZERO)
    left = s.held.shares - covered
    return left if left > STEP * s.held.shares else ZERO


class _Look:
    """One look being worked out: each step moves `now` on and notes what happened."""

    def __init__(self, s: Seen, was: Mind | None) -> None:
        self.s, self.unit = s, s.held.unit
        self.events: list[tuple[datetime, str]] = list(was.owed) if was else []
        self.now = self._begun(was)

    def note(self, words: str) -> None:
        self.events.append((self.s.at, words))

    def _begun(self, was: Mind | None) -> Mind:
        """The mind this look starts from: his fills, and what a buy, a split or a day ends."""
        s, h = self.s, self.s.held
        new = Mind(s.day, h.shares, h.cost, h.shares, split=s.split, dip=s.dip, to=s.at)
        has = f"{count(h.shares)} at {shown(h.cost, self.unit)}"
        if was is None or h.since > was.day:
            self.note(f"Held: {has}")
            return new
        if s.split != was.split:
            self.note(f"A share split: held now {has}, and every level is worked out anew")
            return replace(new, order=was.order)
        start = was.start if was.day == s.day else was.shares
        now = replace(was, day=s.day, shares=h.shares, cost=h.cost, start=start, owed=(), doubt="")
        now = replace(now, sure=was.sure or was.day != s.day, dip=s.dip or was.dip)
        if h.shares != was.shares:
            self.note(f"Held now: {has}; {count(was.shares)} before")
        return self._rebought(now) if _bought(was, h.shares, h.cost) else now

    def _rebought(self, now: Mind) -> Mind:
        """A buy begins the plan anew; a trailing stop hangs on the price, not on the cost, so it
        stands unless the price was at it."""
        h = self.s.held
        half = now.ask if now.ask and now.ask.kind is Kind.HALF else None
        if half and h.shares > half.base:
            half = replace(half, base=h.shares, leaves=h.shares / 2)
        now = replace(now, ask=half, taken=None, base=ZERO, ended=False)
        if now.trails and now.out:
            self.note(
                "Bought after its trailing stop was hit: it no longer trails, the plan counts"
            )
        if now.trails and not now.out:
            return now
        if now.trails:
            now = replace(now, past=now.gap, gap=None)
        return replace(now, stop=None, out=False, trails=False, top=ZERO)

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
            if gap.day == s.day and not now.ended:
                now = replace(now, ask=Ask(Kind.HALF, base / 2, base, s.day))
        if now.gap is not None:
            seen = gap.high if gap is not None and gap.day == now.gap else ZERO
            now = replace(now, high=max(now.high, seen, s.price))
        self.now = now

    def _agreed(self) -> Decimal | None:
        """The stop of the agreed plan, with the lift of a take-profit reached at this look."""
        plan, price = self.s.plan, self.s.price
        if isinstance(plan, str):
            return None
        floor = (plan.stop, self.s.held.cost, plan.tps[0], plan.tps[1])[reached(plan, price)]
        return tick(max(plan.stop, floor), self.unit)

    def levelled(self) -> None:
        """THE ONE STOP: begun, or raised by STEP or more to a level STEP under the price; after a
        gap up it trails, and only a new high raises it, never a dip measured anew."""
        s, now = self.s, self.now
        if now.stop is not None and (now.out or now.ended):
            return
        to, top, trails = self._agreed(), now.top, False
        if now.gap is not None and now.dip is not None:
            trail = tick(now.high * (1 - now.dip), self.unit)
            room = trail is not None and trail * (1 + STEP) <= s.price
            if room and now.high > top:
                to, top = trail, now.high
            elif now.stop is not None:
                to = None
            trails = to is not None or now.stop is not None
        if now.stop is not None:
            rises = to is not None and now.stop * (1 + STEP) <= to <= s.price / (1 + STEP)
            to = to if rises else now.stop
        if trails and not now.trails:
            self.note(FOLLOWS)
        first, self.now = now.stop is None, replace(now, stop=to, top=top, trails=trails)
        if first:
            self.hit()

    def hit(self) -> None:
        """Whether the price is at the stop, or touched it and is not STEP over it again."""
        s, now, stop = self.s, self.now, self.now.stop
        if stop is None:
            return
        over = s.price >= max(stop, now.sold) * (1 + STEP)
        at, price = shown(stop, self.unit), shown(s.price, self.unit)
        out = not over if now.out else s.price <= stop or s.low is not None and not over
        if now.out and over:
            self.note(f"{BACK} {at}: that call no longer stands")
        elif s.low is not None and not now.out:
            low = shown(s.low[1], self.unit)
            back = "" if out else f", and came back to {price}: a stop there would have sold"
            self.note(f"At {clock(s.low[0])} UK it fell to {low}, its stop being {at}{back}")
        elif out and not now.out:
            self.note(f"AT ITS STOP: it is {price}, its stop is {at}")
        to = s.at if now.out else max(now.to or s.low[0], s.low[0]) if s.low else now.to
        sold = now.sold if out else ZERO
        self.now = replace(now, out=out, to=to, sold=sold)

    def targets(self) -> None:
        """The take-profits of the agreed plan, each called once, none while the stop trails: a
        third at the first and the second, the rest at the third (his 20 Dec)."""
        s, now, plan = self.s, self.now, self.s.plan
        if isinstance(plan, str) or now.trails:
            return
        hits, was = reached(plan, s.price), now.taken
        if was is None:  #: reached before the desk followed it: taken as acted on
            was = plan.reached
        now = replace(now, taken=max(hits, was))
        if hits > was:
            self.note(f"It reached take-profit {hits}, {shown(plan.tps[hits - 1], self.unit)}")
            half = now.ask is not None and now.ask.kind is Kind.HALF
            if hits == len(plan.tps):
                now = replace(now, ended=True, ask=None)
            elif not half:
                base, held = now.base or s.held.shares, s.held.shares
                left = min(now.ask.leaves, held) if now.ask else held
                leaves = max(left - (hits - was) * base / 3, ZERO)
                now = replace(now, base=base, ask=Ask(Kind.THIRD, leaves, base, s.day))
        self.now = now

    def asked(self) -> None:
        """A half or a third asked for ends once it is sold, or when its day is over."""
        ask = self.now.ask
        if ask is None:
            return
        if self.s.held.shares <= ask.leaves + STEP * ask.base:
            self.now = replace(self.now, ask=None)
        elif ask.day != self.s.day:
            part = "half" if ask.kind is Kind.HALF else "third"
            self.note(f"The {part} asked for on {ask.day:%a %d %b} was not sold: that call lapses")
            self.now = replace(self.now, ask=None)

    def order(self) -> Order:
        """THE ONE INSTRUCTION, the most urgent that stands."""
        s, now, held = self.s, self.now, self.s.held.shares
        if now.out or now.ended:
            return Order(Kind.ALL, held, None, "stop" if now.out else "end", self._cancel(held))
        if now.ask is not None:
            left = held - now.ask.leaves
            part = left if now.ask.kind is Kind.HALF else min(now.ask.base / 3, left)
            #: The rest goes back under his own stop where that is the higher: never a lower one.
            under = [at for at, _ in s.stops or () if now.stop and now.stop < at < s.price]
            return Order(now.ask.kind, part, max(under, default=now.stop), "", self._cancel(part))
        if now.stop is None:
            return Order(Kind.NOTHING, why="none")
        if s.stops is None:
            return Order(Kind.SET, held, now.stop, "unread", None)
        left, stop = bare(s, now.stop), now.stop
        lower = tuple(sorted(at for at, _ in s.stops if at * (1 + STEP) <= stop))
        return Order(Kind.SET, left, stop, "", lower) if left else Order(Kind.NOTHING)

    def _cancel(self, part: Decimal) -> tuple[Decimal, ...] | None:
        """The levels of his pending stops when they cover shares he is to sell."""
        s = self.s
        if s.stops is None:
            return None
        covered = sum((n for _, n in s.stops), ZERO)
        return tuple(sorted(at for at, _ in s.stops)) if covered + part > s.held.shares else ()


def _troubles(s: Seen, now: Mind) -> dict[str, str]:
    """What is not known or not watched while it stands, by name: each is told when it begins."""
    known = shown(now.stop, s.held.unit) if now.stop else ""
    if s.doubt:
        kept = f" If it was no split, its stop is still {known}" if known else ""
        return {"doubt": f"NOT SURE: {s.doubt}. No signal of it comes until that is clear.{kept}"}
    out = {}
    if isinstance(s.plan, str):
        rest = f"Its stop is still {known}, and watched" if known else "NO STOP OF IT IS WATCHED"
        out["plan"] = f"NOT PLANNED: {s.plan}. {rest}; no take-profit is"
    for name, why in s.missing:
        if name != "dip" or now.dip is None:
            out[name] = why
    if now.stop is None and s.stops == ():
        out["bare"] = "You have no pending stop on it, and the desk knows no level for one"
    return out


def decide(s: Seen, was: Mind | None) -> One:
    """THE ONE INSTRUCTION for a holding at a look, whether he is to be told, and what the next look
    must know. The same answer fills his table: nothing else decides what he is told to do."""
    if s.doubt:  #: nothing is forgotten and nothing learnt until it ends, but for a split seen
        new = Mind(s.day, s.held.shares, s.held.cost, s.held.shares, split=s.split, to=s.at)
        now = was if was and was.split == s.split else new
        now = replace(now, doubt=s.doubt)
        order, events = Order(Kind.NOTHING, why="doubt"), list(was.owed if was else ())
        if was and was.split != s.split:
            events.append((s.at, "A share split shows in your account: no level of it stands"))
    else:
        look = _Look(s, was)
        for step in (look.gapped, look.hit, look.levelled, look.asked, look.targets):
            step()
        now, order, events = look.now, look.order(), look.events
    troubles, before = _troubles(s, now), was.marks if was else ()
    if {"doubt", "plan"} & set(before) - set(troubles):
        events.append((s.at, "Its signals are back"))
    kept, news = _told(s, order, now, was)
    stop = was.stop if was else None
    own = max((level for level, _ in s.stops or ()), default=None)
    if own != now.own and s.stops is not None and not s.doubt:
        least = max((now.stop or ZERO) * (1 + STEP), s.price * (1 - (now.dip or 1)))
        near = own is not None and now.dip is not None and least < own < s.price
        now, news = replace(now, own=own, near=near), news or near
    news = news or now.stop != stop or bool(events) or bool(set(troubles) - set(before))
    if now.stop != stop:
        now = replace(now, since=s.at, to=s.at)
    if news and now.out:
        now = replace(now, sold=s.price)
    now = replace(now, order=kept, marks=tuple(troubles))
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
        return told, order.kind is Kind.NOTHING and told.kind is not Kind.NOTHING
    return order, not (calm and order.kind is Kind.NOTHING)


def count(shares: Decimal) -> str:
    """A number of shares as he reads it: no more decimals than it has, four at most."""
    text = (
        f"{shares:.4f}".rstrip("0").rstrip(".") if shares >= Decimal("0.0001") else "under 0.0001"
    )
    return f"{text} share{'' if text == '1' else 's'}"


def clock(moment: datetime) -> str:
    """A moment as he reads it, on the UK clock."""
    return f"{venues.uk_time(moment):%a %d %b %H:%M}"


def utter(one: One) -> str:
    """THE ONLY WORDS OF AN INSTRUCTION in the desk: the order, on how many shares, and its steps in
    the app in turn. A stop to be cancelled comes first (his 22 Dec), but for one that should be
    selling by now: that is looked at before anything is cancelled."""
    s, o, unit = one.seen, one.order, one.seen.held.unit
    held = s.held.shares
    few = f"{count(o.shares).split(' share')[0]} of your {count(held)}"
    every = f"all {count(held)}" if held != 1 else "your 1 share"
    part = every if o.shares == held else few
    if o.kind is Kind.NOTHING:
        return "NOTHING until you have looked at it in the app" if s.doubt else "NOTHING to do"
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
    if o.kind is Kind.ALL:
        due = one.mind.stop if one.mind.out else None
        firing = o.cancel is None or any(at >= min(s.price, due or at) for at in o.cancel)
        gone = s.stops == () and one.was is not None and one.was.own is not None
        if due and (firing or gone):  #: his 22 Dec: never cancel a stop about to fill, or filled
            look = "look in the app: your own stop may have sold them, or be selling them now"
            first = [look, *(f"if it has not, {step}" for step in first)]
        return f"{o.kind.value}: {part}" + _steps([*first, "sell by hand what is left"])
    left = held - o.shares
    kept = left - sum((n for at, n in s.stops or () if o.level and at >= o.level), ZERO)
    new = []
    if o.level and (o.cancel != () or kept > STEP * held):
        higher = ", or where yours was if that is higher" if o.cancel is None else ""
        new = [f"set a new stop at {shown(o.level, unit)} for the {count(left)} left{higher}"]
    sold = "" if one.mind.sure else ", less any you sold since the open"
    return f"{o.kind.value}: {part}" + _steps([*first, f"sell {count(o.shares)}{sold}", *new])


def _steps(steps: list[str]) -> str:
    """What to do in the app, in turn: between a stop cancelled and the next nothing protects it."""
    if len(steps) < 2:
        return "".join(f": {step}" for step in steps)
    told = "; ".join(f"{i}) {step}" for i, step in enumerate(steps, 1))
    return f". Do these one after another, now: {told}"
