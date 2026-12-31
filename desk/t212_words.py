"""t212_words - THE MESSAGE AND THE TABLE ROW OF A HOLDING ON TRADING 212 (his 22 Dec 2026). Both
begin with the one instruction, in the words of desk.t212_one alone; the age of the price comes
next; the facts stand below, but none of a stale one. No fact here tells him to do anything. No
broker, no clock and no file is asked here."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, time, timedelta
from decimal import Decimal

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.t212_one import PER_CENT, One, Seen, clock, count, reached, utter
from desk.t212_track import shown

TABLE_HOURS = (("morning", time(7, 40), time(10)), ("afternoon", time(14, 15), time(16, 30)))
TABLE_ROWS = 4  #: holdings to one Telegram, which cuts a message at 4,096 characters
OLD_PRICE = "STALE: "  #: heads what is said of a price too old to act on: it carries no instruction
OLD_AFTER = timedelta(minutes=5)  #: a last trade older than this carries no order (his 29 Dec)
HIS_CHOICE = "That is your choice; the desk does not ask you to lower a stop."


def aged(line: Line | None, seen: Sequence[Timed], at: datetime) -> tuple[str, str]:
    """HOW OLD A PRICE IS: the word that heads a message (none when fresh) and its second line.
    Trading 212 gives its price no time, so the age is that of the last trade the desk holds: a
    minute with no dealing repeats an old price."""
    shut = "; the market is shut" if line and venues.open_at(line.venue, at) is None else ""
    trade = next((b for b in reversed(seen) if b.volume), None)
    if trade is None:
        return OLD_PRICE, f"{OLD_PRICE}last trade not known{shut}."
    minutes = max(-((trade.start - at) // timedelta(minutes=1)), 0)
    age = f"{minutes} min" if minutes < 120 else f"{minutes // 60} h {minutes % 60} min"
    if at - trade.start > OLD_AFTER:
        return OLD_PRICE, f"{OLD_PRICE}last traded {clock(trade.start)} UK, {age} ago{shut}."
    return "", f"Price {age} old{shut}."


def message(one: One, age: tuple[str, str]) -> str:
    """What he is sent of a holding: the instruction, the age of its price, what happened, what is
    so. What did not reach him before comes with its own time, below what is true now."""
    if age[0] == OLD_PRICE:
        return "\n".join([_head(one, OLD_PRICE), age[1]])
    happened = _happened(one.events, one.seen.at)
    facts, stop = _facts(one), one.mind.stop
    if (
        len(facts) == 2
        and facts[0].startswith("Its stop: ")
        and stop is not None
        and facts[1].startswith("Your own stop: ")
        and one.seen.stops is not None
    ):
        short = _short(one, stop, facts)
        if not happened and len(short) + len(age[1]) < 90:
            return "\n".join([_head(one, age[0]), f"{age[1]} {short}"])
        if len(happened) > 1:  # what happened keeps its lines; the stops share one
            facts = [" ".join(facts)]
    return "\n".join([_head(one, age[0]), age[1], *happened, *facts])


def _short(one: One, stop: Decimal, facts: list[str]) -> str:
    """The stop that counts and his own, in one short line."""
    own = facts[1].removeprefix("Your own stop: ").removesuffix(".")
    said = _cost_words(one.seen, stop, sold="")
    return f"Stop {shown(stop, one.seen.held.unit)}{said}; yours {own}."


def _happened(events: Sequence[tuple[datetime, str]], at: datetime) -> list[str]:
    """What happened, in order of time; what did not reach him when it did says so."""
    return [
        (f"SENT LATE, of {clock(when)} UK: " if when < at else "") + f"{words}."
        for when, words in events
    ]


def row(one: One, age: tuple[str, str]) -> str:
    """The same holding in the table he is sent twice a day: the same instruction and facts; of an
    old price, that it is stale and nothing more."""
    if age[0] == OLD_PRICE:
        return "\n  ".join([_head(one, OLD_PRICE), age[1]])
    held = f"{count(one.seen.held.shares)} at {shown(one.seen.held.cost, one.seen.held.unit)}"
    facts = [f"Held: {held}.", *_facts(one)]
    return "\n  ".join([_head(one, age[0]), age[1], *facts, *_target(one)])


def _head(one: One, stale: str) -> str:
    held = one.seen.held
    if stale:
        return f"{stale}T212 {held.ticker}: the price is stale, no instruction"
    return f"T212 {held.ticker} {shown(one.seen.price, held.unit)}: {utter(one)}"


def _facts(one: One) -> list[str]:
    """The stop that counts, his own beside it, and what is not known while it is not."""
    s, now, unit = one.seen, one.mind, one.seen.held.unit
    troubles = [f"{words}." for words in one.troubles.values()]
    if s.doubt:
        return troubles
    out = []
    if now.stop is not None:
        kind = "trailing the price since its gap up" if now.trails else "the agreed one"
        said = _cost_words(s, now.stop, sold=" if it sold all held")
        out.append(f"Its stop: {shown(now.stop, unit)}, {kind}{said}.")
    if s.stops is None:
        own = "cannot be read from here"
    else:
        levels = [
            f"{shown(at, unit)} on {count(n)}"
            + (", over the price: it should have sold" if at >= s.price else "")
            for at, n in sorted(s.stops, reverse=True)
        ]
        own = "; ".join(levels) or "none pending"
        own += "".join(f"; a sale at {shown(at, unit)} on {count(n)}" for at, n in s.limits)
    return [*out, f"Your own stop: {own}.", *_near(one), *troubles]


def _cost_words(s: Seen, stop: Decimal, sold: str) -> str:
    """What a stop would lose from today's price and what it makes on what he paid, in pounds (the
    prices are pounds in every unit). Where the two losses are one figure, it is said once."""
    lose = (s.price - stop) * s.held.shares
    over = (stop - s.held.cost) * s.held.shares  #: negative: under cost
    if lose > 0 and lose == -over:
        return f", losing £{lose:,.2f} from the price and cost{sold}"
    from_price = f", losing £{lose:,.2f} from the price{sold}" if lose > 0 else ""
    if over == 0:
        return f"{from_price}, at cost"
    if over > 0:
        return f"{from_price}, £{over:,.2f} over cost"
    return f"{from_price}, £{-over:,.2f} under cost"


def _near(one: One) -> list[str]:
    """That his own stop sits nearer than a normal dip, over the one that counts: no advice. It is
    worked out at this look, from stops read at it, and left out beside a call to sell."""
    s, now, own = one.seen, one.mind, max((at for at, _ in one.seen.stops or ()), default=None)
    if own is None or now.dip is None or one.order.kind.value.startswith("SELL"):
        return []
    counts = max((now.stop or Decimal(0)) * (1 + PER_CENT), s.price * (1 - now.dip))
    if not counts < own < s.price:
        return []
    under = f"{shown(own, s.held.unit)} is {(s.price - own) / s.price:.1%} under the price"
    dip = f"its normal dip of {now.dip:.1%}: an ordinary dip would reach it"
    return [f"Your stop at {under}, nearer than {dip}. {HIS_CHOICE}"]


def _target(one: One) -> list[str]:
    """Its next take-profit, for the table."""
    s, now = one.seen, one.mind
    if s.doubt or isinstance(s.plan, str):
        return []
    if now.trails:
        return ["Its take-profits do not count while its stop trails."]
    left: Sequence[Decimal] = s.plan.tps[reached(s.plan, s.price, now) :]
    if not left:
        return ["Its three take-profits are all reached."]
    return [f"Next take-profit: {shown(left[0], s.held.unit)}."]


def gone(ticker: str, owed: Sequence[tuple[datetime, str]], at: datetime) -> str:
    """A holding no longer in his account, with what happened to it and did not reach him."""
    return "\n".join([f"T212 {ticker}: no longer held.", *_happened(owed, at)])


def tables(looked: Sequence[tuple[One, tuple[str, str]]], at: datetime) -> dict[str, str]:
    """THE TABLE OF EVERY HOLDING that is due now, by its message's name, TABLE_ROWS holdings to one
    Telegram; none on a day London is shut or outside the hours of TABLE_HOURS."""
    local, today = venues.uk_time(at), venues.uk_time(at).date()
    due = [name for name, first, last in TABLE_HOURS if first <= local.time() < last]
    if not due or venues.sessions("LSE", today, today) != (today,):
        return {}
    rows = [row(one, age) for one, age in looked]
    head = f"T212 TABLE {due[0]}, {clock(at)} UK, {len(rows)} holding{'s' * (len(rows) != 1)}"
    return {
        f"t212 table {due[0]} {today} {i // TABLE_ROWS}": "\n\n".join(
            [head, *rows[i : i + TABLE_ROWS]]
        )
        for i in range(0, max(len(rows), 1), TABLE_ROWS)
    }
