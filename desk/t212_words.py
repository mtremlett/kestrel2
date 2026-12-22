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
            f" {level(g.memory.told, u)}: sell the rest, {h.shares:.4f} sh"
        )
    elif g.gap and g.sell:
        out[f"{h.isin} gap {g.gap.day}"] = (
            f"T212 GAP UP: {name} opened {shown(g.gap.open, u)}, {g.gap.open / g.gap.close - 1:.1%}"
            f" over its last close {shown(g.gap.close, u)}, now {price}: {_half(g)}"
        )
    if g.memory.told and g.rise is not None:
        out[f"{h.isin} trail {g.memory.told}"] = (
            f"T212 RAISE STOP: {name} {price}: raise the stop from {shown(g.memory.stop, u)}"
            f" to {level(g.rise, u)}, one normal dip ({_dip(g)}) under the high since its gap"
        )
    if g.tight:
        out[f"{h.isin} tight {g.memory.stop}"] = (
            f"T212 STOP TOO TIGHT: {name} {price}: your stop {shown(g.memory.stop, u)} is"
            f" {(g.price - g.memory.stop) / g.price:.1%} under the price, and this fund's normal"
            f" dip is {_dip(g)}: {_room(g)}"
        )
    if g.bare:
        out[f"{h.isin} unprotected"] = f"T212 UNPROTECTED: {name} {price}: {_bare(g)}"
    return out


def _noted(g: Guide) -> dict[str, str]:
    """What he is told that asks for a look in the app, not for a trade: a doubt, a low missed."""
    h, u, out = g.held, g.held.unit, {}
    name, price = h.ticker, shown(g.price, u)
    if g.doubt:
        fact = f". If it was no split, its agreed stop is {shown(g.agreed, u)}" if g.agreed else ""
        out[f"{h.isin} doubt"] = (
            f"T212 NOT SURE: {name} {price}: {g.doubt}. The desk has no record of it, so it gives"
            f" no instruction for this holding: look at it in the app{fact}"
        )
    if g.crossed:
        bar, stop = g.crossed
        out[f"{h.isin} crossed {stop}"] = (
            f"T212 TRAIL CROSSED: {name} fell to {shown(bar.low, u)} at {_clock(bar.start)} UK, at"
            f" or under its trailing stop {level(stop, u)}, and is {price} now. A stop there would"
            " have sold: check whether yours did"
        )
    return out


def _dip(g: Guide) -> str:
    """The normal dip in words, with the sessions it was measured on when they are few."""
    if g.dip is None:
        return "not known"
    return f"{g.dip:.1%}" + (f" (of {g.sessions} sessions)" if g.sessions < DIP_SESSIONS else "")


def _half(g: Guide) -> str:
    """What to do on a gap up, with a warning when a sale of the morning may have been missed."""
    h = g.held
    rest = f", and a stop on the rest at {level(g.aim, h.unit)}" if g.aim and g.memory.told else ""
    unsure = "" if g.memory.sure else " (less any you have already sold since the open)"
    return f"SELL HALF now, {g.sell:.4f} of {h.shares:.4f} sh{unsure}{rest}"


def _room(g: Guide) -> str:
    """The nearest level that is not too tight, and the pounds moving his stop there risks: every
    price here is in pounds, a GBX line's too (t212_track.PER_UNIT); `shown` alone writes pence."""
    more = (g.memory.stop - g.memory.fair) * (g.held.shares - g.bare)
    return (
        "an ordinary dip would sell it; one normal dip under is"
        f" {level(g.memory.fair, g.held.unit)}, £{more:,.0f} more at risk"
    )


def _bare(g: Guide) -> str:
    """How many of his shares have no pending stop, and where one should sit."""
    h = g.held
    some = "no pending stop" if g.bare == h.shares else f"no pending stop on {g.bare:.4f} of its"
    where = f"; set one at {level(g.aim, h.unit)}" if g.aim is not None else ""
    return f"{some}{'' if g.bare == h.shares else f' {h.shares:.4f} sh'}{where}"


def sells(g: Guide, plan: Plan | str) -> str:
    """THE ONE SALE that stands, by the names of the watch's states, "" for none: all at the agreed
    stop, all at the trailing one, half on a gap up, then the plan's take-profits. After a gap up
    the trail replaces the plan's stop and take-profits (his 21 Dec): one level, never two."""
    stands = "" if isinstance(plan, str) or g.doubt else state(plan, g.price)
    if stands.startswith("AT OR UNDER") and not g.memory.told:
        return "stop"
    if g.hit:
        return "trail hit"
    if g.sell:
        return "gap"
    return stands[3:6].lower() if stands.startswith("AT TP") and not g.memory.told else ""


def told_to_do(g: Guide, plan: Plan | str) -> str:
    """THE ONE PLAIN INSTRUCTION for a holding: what sells comes first, then a missing stop, then
    a take-profit, then a stop badly set; HOLD only when his stops were
    read, one of the desk's is watched, and none of it is so."""
    u = g.held.unit
    stands = "" if isinstance(plan, str) or g.doubt else state(plan, g.price)
    agreed = "" if isinstance(plan, str) else shown(plan.stop, u)
    sale = sells(g, plan)
    tests = (
        (bool(g.doubt), "NOT SURE: a split or a real move, so no instruction. Look in the app"),
        (sale == "stop", f"SELL: at or under its agreed stop {agreed}"),
        (
            sale == "trail hit",
            f"SELL THE REST: it fell to its trailing stop {level(g.memory.told, u)}",
        ),
        (sale == "gap", _half(g)),
        (sale.startswith("tp"), stands),
        (g.bare > ZERO, f"NO STOP: {_bare(g)}"),
        (g.stops is None, "YOUR STOPS COULD NOT BE READ: check this one in the app"),
        (g.tight, f"STOP TOO TIGHT: {_room(g)}"),
        (g.rise is not None, f"RAISE STOP TO {level(g.rise or ZERO, u)}"),
    )
    blind = isinstance(plan, str) and not g.memory.told  #: no stop of the desk's is watched
    calm = "AGREED STOP NOT CHECKED: watch it in the app" if blind else "HOLD"
    return next((words for true, words in tests if true), calm)


def row(g: Guide, plan: Plan | str, age: str) -> str:
    """One holding of the table he is sent twice a day: the instruction, then the numbers."""
    h, u, stop = g.held, g.held.unit, g.stops.level if g.stops else ZERO
    away = g.price - stop
    where = "not read" if g.stops is None else "none pending"
    if stop:
        covered = h.shares - g.bare
        where = f"{shown(stop, u)}, {away / g.price:.1%} or £{away * covered:,.0f} under the price"
        where += f", on {covered:.4f} of {h.shares:.4f} sh" if g.bare else ""
    if g.doubt:
        target = "not known"
        target += f"; its agreed stop, if it was no split, {shown(g.agreed, u)}" if g.agreed else ""
    elif g.memory.told:
        target = f"none: the rest trails at {level(g.memory.told, u)}"
    elif isinstance(plan, str):
        target = f"not planned ({plan})"
    elif plan.reached == len(plan.tps):
        target = "all three reached"
    else:
        target = f"TP{plan.reached + 1} {shown(plan.tps[plan.reached], u)}"
    return (
        f"{h.ticker}: {told_to_do(g, plan)}\n"
        f"  Last {shown(g.price, u)}, {h.shares:.4f} sh\n"
        f"  Stop {where}\n"
        f"  Normal dip {_dip(g)}. Next target {target}\n"
        f"  {age}"
    )
