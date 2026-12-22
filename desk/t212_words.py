"""t212_words - WHAT HE IS TOLD OF A HOLDING ON TRADING 212 (his 21 and 22 Dec 2026): each state of
desk.t212_guide in words, the one sale that stands when several would, how old the price is,
and the row of the table he is sent twice a trading day. Every price here is in pounds; only
`shown` writes pence. No broker, no clock and no file is asked here."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import ROUND_DOWN, Decimal

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.strategy_parts import ZERO
from desk.t212_dip import DIP_SESSIONS
from desk.t212_guide import Guide
from desk.t212_track import Plan, shown, state

SELL_ALL = ("stop", "trail hit", "tp3")  #: the sales of a whole holding, as `sells` names them
PRICE_LATE = timedelta(minutes=5)  #: a price older than this is said LATE (his 22 Dec)


def level(value: Decimal, unit: str) -> str:
    """A stop to type, in Trading 212's own quote, cut down to its last decimal, so one typed as
    told is never found TOO TIGHT."""
    return shown(value.quantize(Decimal("0.0001" if unit == "GBX" else "0.01"), ROUND_DOWN), unit)


def dated(line: Line | None, seen: Sequence[Timed], unit: str, at: datetime) -> tuple[str, str]:
    """HOW OLD A PRICE IS: the word that heads a message (none when fresh) and the line that ends
    it. Trading 212 gives its price no time, so the age is that of the newest dated price the desk
    holds, from the start of its minute: LATE when over PRICE_LATE, NOT KNOWN with none. A minute
    with no trade carries the last trade's price, so that trade's time is told too."""
    read = f"Price read {venues.uk_time(at):%H:%M} UK (Trading 212 gives it no time)"
    shut = " The market is shut." if line and venues.open_at(line.venue, at) is None else ""
    if not seen:
        return "PRICE AGE NOT KNOWN, ", f"{read}; the desk holds no dated price for it.{shut}"
    newest, trade = seen[-1], next((b for b in reversed(seen) if b.volume), None)
    minutes = -((newest.start - at) // timedelta(minutes=1))
    age = f"{minutes} min" if minutes < 120 else f"{minutes // 60} h {minutes % 60} min"
    late = at - newest.start > PRICE_LATE
    dealt = "" if trade is None or trade is newest else f", last traded {_clock(trade.start)}"
    told = (
        f"{read}; newest dated price {shown(newest.close, unit)} at {_clock(newest.start)}"
        f" UK{dealt}, {age} old{': LATE' if late else ''}.{shut}"
    )
    return (f"LATE by {age}, " if late else ""), told


def _clock(moment: datetime) -> str:
    return f"{venues.uk_time(moment):%a %d %b %H:%M}"


def said(g: Guide) -> dict[str, str]:
    """Each guidance state that stands now, by its key and the words he is told when it is new."""
    h, u, out = g.held, g.held.unit, {}
    name, price = h.ticker, shown(g.price, u)
    for why in () if g.doubt else g.missing:  #: the doubt is why
        out[f"{h.isin} unread {' '.join(why.split()[:2])}"] = f"T212 DATA: {name}: {why}"
    out.update(_noted(g))
    if g.hit:
        out[f"{h.isin} trail hit"] = (
            f"T212 TRAIL HIT: {name} {price} at or under its trailing stop"
            f" {level(g.counts, u)}: {_sale(g)}"
        )
    elif g.gap and g.sell:
        out[f"{h.isin} gap {g.gap.day}"] = (
            f"T212 GAP UP: {name} opened {shown(g.gap.open, u)}, {g.gap.open / g.gap.close - 1:.1%}"
            f" over its last close {shown(g.gap.close, u)}, now {price}: {_half(g)}"
        )
    if g.counts and not g.doubt:
        own = f" own {g.memory.stop}" if g.low else ""
        out[f"{h.isin} level {g.counts}{own}"] = _level(g)
    if g.tight:
        out[f"{h.isin} tight {g.memory.stop}"] = (
            f"T212 STOP TOO TIGHT: {name} {price}: your stop {shown(g.memory.stop, u)} is"
            f" {(g.price - g.memory.stop) / g.price:.1%} under the price, and this fund's normal"
            f" dip is {_dip(g)}: {_room(g)}"
        )
    if g.fallen:
        out[f"{h.isin} stop"] = (
            f"T212 STOP: {name} {price} at or under its stop {level(g.counts, u)}: {_sale(g)}"
        )
    if g.bare:
        out[f"{h.isin} unprotected"] = f"T212 UNPROTECTED: {name} {price}: {_bare(g)}"
    return out


def _noted(g: Guide) -> dict[str, str]:
    """What he is told that asks for a look in the app, not for a trade: a doubt, a low missed."""
    h, u, out = g.held, g.held.unit, {}
    name, price = h.ticker, shown(g.price, u)
    if g.doubt:
        fact = f". If it was no split, its stop is still {level(g.counts, u)}" if g.counts else ""
        out[f"{h.isin} doubt"] = (
            f"T212 NOT SURE: {name} {price}: {g.doubt}. The desk has no record of it, so it gives"
            f" no instruction for this holding: look at it in the app{fact}"
        )
    if g.crossed:
        bar, stop = g.crossed
        out[f"{h.isin} crossed {stop}"] = (
            f"T212 TRAIL CROSSED: {name} fell to {shown(bar.low, u)} at {_clock(bar.start)} UK, at"
            f" or under its trailing stop {level(stop, u)}, and is {price} now. A stop there would"
            f" have sold: check whether yours did. If you still hold it, its stop is"
            f" {level(g.counts, u)}"
        )
    return out


def _dip(g: Guide) -> str:
    """The normal dip in words, with the sessions it was measured on when they are few."""
    if g.dip is None:
        return "not known"
    return f"{g.dip:.1%}" + (f" (of {g.sessions} sessions)" if g.sessions < DIP_SESSIONS else "")


def count(shares: Decimal) -> str:
    """A number of shares as he reads it: no more decimals than it has, four at most."""
    text = f"{shares:.4f}".rstrip("0").rstrip(".")
    return f"{text} share{'' if text == '1' else 's'}"


def _half(g: Guide) -> str:
    """What to do on a gap up: the sale, the stop on what is left and the one it replaces, with a
    warning when a sale of the morning may have been missed."""
    h, own, rest = g.held, g.memory.stop, ""
    if g.counts:
        old = f", in place of yours at {shown(own, h.unit)}" if own else ""
        rest = f". Then set the stop on the rest at {level(g.counts, h.unit)}{old}"
        rest += ". From now that stop follows the price up, and its take-profits no longer count"
    unsure = "" if g.memory.sure else ", less any you have already sold since the open"
    return f"SELL HALF now, {count(g.sell).split()[0]} of your {count(h.shares)}{unsure}{rest}"


def _sale(g: Guide) -> str:
    """The sale of all he holds, and whether his own pending stop should be making it."""
    own, all_ = g.memory.stop, f"all {count(g.held.shares)}"
    if g.stops is not None and own >= g.price and not g.bare:
        should = f"your own stop at {shown(own, g.held.unit)} should be selling {all_}"
        return f"{should}: check that it has, and sell by hand if not"
    return f"SELL {all_} now, by hand"


def _level(g: Guide) -> str:
    """The stop that counts, told each time it is new, and what that asks of his own pending one."""
    u, own = g.held.unit, g.memory.stop
    stop = level(g.counts, u)
    if g.stops is None:
        ask = f"set yours to {stop} if it is lower (it cannot be read from here)"
    elif g.bare:
        ask = _bare(g)
    elif g.low:
        ask = f"raise yours from {shown(own, u)} to {stop}"
    else:
        ask = f"yours, at {shown(own, u)}, already covers it: nothing to do"
    why = "trailing under the high since its gap up" if g.memory.told else "the agreed one"
    head = "RAISE STOP" if g.low else "STOP LEVEL"
    return f"T212 {head}: {g.held.ticker} {shown(g.price, u)}: its stop is {stop}, {why}; {ask}"


def _room(g: Guide) -> str:
    """Where a stop too tight should go, the one that counts or one normal dip under when none is
    known, and the pounds moving it there risks: every price here is in pounds, a GBX line's too
    (t212_track.PER_UNIT); `shown` alone writes pence."""
    to = g.counts or g.memory.fair
    more = (g.memory.stop - to) * (g.held.shares - g.bare)
    return (
        f"an ordinary dip would sell it; move it down to {level(to, g.held.unit)},"
        f" £{more:,.0f} more at risk"
    )


def _bare(g: Guide) -> str:
    """How many of his shares have no pending stop, and where to set one."""
    h = g.held
    some = "" if g.bare == h.shares else f" on {count(g.bare).split()[0]} of its {count(h.shares)}"
    none = f"you have no pending stop{some}"
    if g.aim is None:
        return none
    if g.counts:
        return f"{none}: set one at {level(g.aim, h.unit)}"
    return f"{none}, and none is agreed for it: one normal dip under is {level(g.aim, h.unit)}"


def reached(plan: Plan, price: Decimal) -> int:
    """How many of its three take-profits the price now stands at or over."""
    return sum(price >= tp for tp in plan.tps)


def lifted(plan: Plan, price: Decimal) -> Decimal:
    """The agreed stop with what a take-profit reached now does to it: the first lifts it to the
    buy, the second to the first (his 20 Dec), so that the message of it names the level."""
    hit = reached(plan, price)
    floor = (ZERO, plan.holding.cost, plan.tps[0], plan.tps[1])[hit] if hit > plan.reached else ZERO
    return max(plan.stop, floor)


def sells(g: Guide, plan: Plan | str) -> str:
    """THE ONE SALE that stands, by the names of the watch's states, "" for none: all at the agreed
    stop, all at the trailing one, half on a gap up, then the plan's take-profits. After a gap up
    the trail replaces the plan's stop and take-profits (his 21 Dec): one level, never two."""
    if g.fallen:
        return "stop"
    stands = "" if isinstance(plan, str) or g.doubt else state(plan, g.price)
    if g.hit:
        return "trail hit"
    if g.sell:
        return "gap"
    return stands[3:6].lower() if stands.startswith("AT TP") and not g.memory.told else ""


def told_to_do(g: Guide, plan: Plan | str) -> str:
    """THE ONE PLAIN INSTRUCTION for a holding: what sells comes first, then a missing stop, then a
    stop badly set; HOLD only when his stops were read, one of the desk's is watched, and none of it
    is so."""
    sale, stop = sells(g, plan), level(g.counts, g.held.unit)
    stands = "" if isinstance(plan, str) or g.doubt else state(plan, g.price)
    tests = (
        (bool(g.doubt), "NOT SURE: a split or a real move, so no instruction. Look in the app"),
        (sale in ("stop", "trail hit"), f"AT ITS STOP: {_sale(g)}"),
        (sale == "gap", _half(g)),
        (sale.startswith("tp"), stands),
        (g.bare > ZERO, f"NO STOP: {_bare(g)}"),
        (g.stops is None, f"CHECK YOUR STOP in the app: it cannot be read, and should be {stop}"),
        (g.tight, f"STOP TOO TIGHT: {_room(g)}"),
        (g.low, f"RAISE STOP TO {stop}"),
    )
    calm = "HOLD" if g.counts else "NO STOP OF ITS IS WATCHED: look at it in the app"
    return next((words for true, words in tests if true), calm)


def row(g: Guide, plan: Plan | str, age: str) -> str:
    """One holding of the table he is sent twice a day: the instruction, then the numbers."""
    h, u, own = g.held, g.held.unit, g.stops.level if g.stops else ZERO
    where = "not read" if g.stops is None else "none pending"
    if own:
        covered, away = h.shares - g.bare, g.price - own
        where = f"{shown(own, u)}, {away / g.price:.1%} or £{away * covered:,.0f} under the price"
        where += f", on {count(covered).split()[0]} of {count(h.shares)}" if g.bare else ""
    kind = "trailing" if g.memory.told else "agreed"
    counts = f"{level(g.counts, u)} ({kind})" if g.counts else "none known"
    if g.doubt or g.memory.told:
        target = "none while in doubt" if g.doubt else "none: its stop trails the price"
    elif isinstance(plan, str):
        target = f"not planned ({plan})"
    else:
        left = plan.tps[plan.reached : plan.reached + 1]
        target = f"TP{plan.reached + 1} {shown(left[0], u)}" if left else "all three reached"
    return (
        f"{h.ticker}: {told_to_do(g, plan)}\n"
        f"  Last {shown(g.price, u)}, {count(h.shares)}\n"
        f"  Its stop {counts}. Yours {where}\n"
        f"  Normal dip {_dip(g)}. Next target {target}\n"
        f"  {age}"
    )
