"""rounds - EACH VENUE'S ORDERS FOR THE DAY, as the desk unattended makes them: the venues
whose round is owed (`_pending`), the round itself by the money path's own day on the bars
saved before today (`_round`), and the round owed once more of orders the desk itself
cancelled or the round cap carried (`_again`, R-RUNNER-395)."""

from __future__ import annotations

import csv
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import TypeVar

from desk import (
    balanced,
    bar_rounds,
    bars,
    book,
    conformance_tape,
    day,
    halt,
    incubation,
    placing,
    restop,
    tickets,
    trend,
    venues,
    watch,
)
from desk.bar_rounds import _fit as _fit
from desk.lines import TRADED, YARDSTICK, Line
from desk.orders import Aged, is_zoo
from desk.running_notes import (
    HEAD,
    MACHINERY,
    ORDERS,
    TROUBLE,
    VENUES,
    ZOO_NOTE,
    Desk,
    _note,
    notes,
)
from desk.store import Bar

#: the ladder's kill verdicts, a file in the desk's root beside INCUBATE: one strategy name a line
KILLED_ON = "KILLED"
JUDGED_ON = "judged.csv"  #: what each round judged: at, round, words; kept beside the notes
T = TypeVar("T")  #: what a switch file's reader hands (_read)
RESTOP = "the stops"  #: among the symbols a round is owed again for: its pass over the stops alone


def _pending(root: Path, now: datetime, seen: watch.Look | None, once: bool = True) -> list[str]:
    """The venues whose round is owed now: in continuous trading, with no round of today's on
    the record (not once: the intraday rounds, whatever is), and, of the market's own venue,
    once the look has read a bar of the session (watch.EARLY). A failed look holds every round."""
    if seen is None:
        return []
    done = {note.what for note in notes(root) if note.at.date() == now.date()}
    trading = {venue: venues.open_at(venue, now) for venue in VENUES}
    return [
        venue
        for venue, hours in trading.items()
        if hours and now < hours.close and not (once and ORDERS.format(venue) in done)
        if venues.uk_time(now).time() >= conformance_tape.STARTS[venue]
        if not (venue == YARDSTICK.venue and seen.unread.get(YARDSTICK) == watch.EARLY)
    ]


def _owed(root: Path, day: date) -> list[halt.Blocker]:
    """The blockers whose refused buys are owed once more: the round cap's and a lost link's, and a
    halt's only when every halt of the day was the pre-flight's and none is in force now."""
    from desk.command import PREFLIGHT  # the one home of its name; command imports this module

    owed = [halt.Blocker.CARRIED, halt.Blocker.BROKER]
    called = halt.on(root, day)  #: his halt and the day's loss ask none
    if called and not halt.in_force(root) and all(h.by == PREFLIGHT for h in called):
        owed.append(halt.Blocker.HALT)
    return owed


def _again(root: Path, now: datetime, seen: watch.Look | None) -> dict[str, set[str]]:
    """THE ROUND OWED ONCE MORE (R-RUNNER-395): of a venue still trading whose round is on the
    record and not yet made again, the symbols of orders the desk ITSELF cancelled today,
    or the round cap carried (the morning's list), with nothing filled under the id or its -r1;
    only those go again (book.send: <id>-r1 for one the broker holds cancelled, else its id).
    RESTOP, for a pass over the stops still owed (restop.stops_owed), at each step."""
    path = root / book.CANCELS
    if seen is None:
        return {}
    mine = set[str]()
    if path.exists():
        with path.open(newline="", encoding="utf-8") as rows:
            mine = {row[0] for row in csv.reader(rows) if row[1:] == [now.date().isoformat()]}
    if (root / halt.BLOCKED / f"{now.date()}.csv").exists():  #: R-RUNNER-473: the round cap's own
        listed = halt.morning(root, now.date())  #: BROKER: a link lost at the round's start
        mine |= {b.order_id for k in _owed(root, now.date()) for b in listed[k]}
    done = {note.what for note in notes(root) if note.at.date() == now.date()}
    filled = {fill.order_id for fill in book.fills(root) if fill.day == now.date()}
    out = dict[str, set[str]]()
    for venue in VENUES:
        hours = venues.open_at(venue, now)
        if not hours or now >= hours.close or ORDERS.format(venue) not in done:
            continue
        cut = {
            line.symbol
            for line in TRADED
            if line.venue == venue
            for oid in mine
            if oid.endswith(f"-{line.symbol}")  #: dated its bar's session: no date stamp
            if not {oid, f"{oid}-r1"} & filled
            if f"{ORDERS.format(venue)} again" not in done
        }
        if restop.stops_owed(root, now, venue):
            cut.add(RESTOP)
        if cut:
            out[venue] = cut
    return out


def _live(
    hot: Path, lines: Collection[Line], now: datetime
) -> tuple[dict[str, Decimal], dict[str, Aged]]:
    """Each line's live price (R-MONEY-74): the close of its latest five-minute bar of today's
    session in the fast store, so a gap-down open is sized and stopped by it; and how old
    each is at now, from the end of its bar (RB-789). A line the store never held, or with no
    bar yet today, has neither."""
    out, aged = dict[str, Decimal](), dict[str, Aged]()
    for line in lines:
        try:
            held = bars.five(hot, line, venues.hours(line.venue, now.date()).open, now)
        except LookupError:  # the store never held this line: no live price, never a guess
            continue
        if ended := [b for b in held if b.start + watch.BAR <= now]:  #: never one still forming
            out[line.symbol] = ended[-1].close
            aged[line.symbol] = now - (ended[-1].start + watch.BAR), watch.BAR
    return out, aged


def _trade(
    desk: Desk,
    broker: placing.Paper,
    saved: Mapping[Line, Sequence[Bar]],
    now: datetime,
    tell: book.Tell,
    step: list[book.Sent] | None,
    market: Mapping[str, Sequence[Bar]] | None = None,
    judged: list[day.Judged] | None = None,
) -> Sequence[book.Sent]:
    """The money path's day on the saved bars, each line's live price and its age handed to it,
    the rules the INCUBATE file names (incubation.handed; no file: none, the switch off) and the
    strategies the KILLED file names (_killed: none buys, incubating or not; a name no
    rule bears is told)."""
    today, root, (live, aged) = now.date(), desk.root, _live(desk.hot, saved, now)
    rates, held_back = desk.rates(today), "no strategy is held back as killed this round"
    on, after = incubation.INCUBATE_ON, "nothing incubates today"
    incubating = _read(root, tell, on, incubation.handed, tuple[incubation.Incubated, ...](), after)
    killed = _read(root, tell, KILLED_ON, _killed, frozenset[str](), held_back)
    incubating = tuple(replace(one, killed=one.name in killed) for one in incubating)
    on, after = tickets.TICKETS_ON, "no judged strategy trades this round"
    handed = _read(root, tell, on, tickets.handed, None, after)
    if stray := sorted(killed - incubation.rules().keys()):  #: misnamed: told, the rest held back
        why = f"{', '.join(stray)}: no rule of the desk's; the rest held back."
        tell(f"{KILLED_ON} refused", why)
    return day.trade(
        desk.root,
        saved,
        broker,
        desk.room,
        today,
        rates,
        tell,
        killed=killed,
        zoo=desk.zoo,
        step=step,
        live=live,
        incubating=incubating,
        market=market,
        judged=judged,
        handed=handed,
        aged=aged,
    )


def _four(
    desk: Desk,
    broker: placing.Paper,
    saved: Mapping[Line, Sequence[Bar]],
    at: tuple[datetime, str],
    went: list[book.Sent],
) -> tuple[book.Sent, ...]:
    """The plain four-line holding's buys (balanced.trade), after the desk's own day and in the
    round's one list (went: the step's, or this round's orders so far: the one cap counts them),
    only in London's first round of the day (at: the moment and the venue, none on a round again)
    and with its switch file (_balanced). None there: as before; a bad one: told, nothing bought."""
    now, venue = at
    if venue != balanced.BALANCED_LINES[0].venue:
        return ()
    tell, on = partial(_note, desk.root, now), balanced.BALANCED_SWITCH
    if not _read(desk.root, tell, on, _balanced, False, "the four-line holding buys none"):
        return ()
    first, today = len(went), now.date()
    balanced.trade(desk.root, broker, (today, tell), saved, desk.rates(today), went, desk.room)
    return tuple(went[first:])


def _read(root: Path, tell: book.Tell, on: str, read: Callable[[Path], T], none: T, so: str) -> T:
    """What a switch file's reader hands; a file refused or unreadable is told with what follows,
    and hands none (tickets: no judged buy or sale): the desk's day goes on (pattern 20)."""
    try:
        return read(root)
    except (OSError, ValueError) as refused:
        tell(f"{on} refused", f"{refused}; {so}.")
        return none


def _balanced(root: Path) -> bool:
    """Whether the four-line holding is on: its file's one line names its four lines, each once
    and no other, in any order; anything else is refused. No file: off."""
    path, four = root / balanced.BALANCED_SWITCH, [ln.symbol for ln in balanced.BALANCED_LINES]
    if not path.exists():
        return False
    said = path.read_text(encoding="utf-8-sig").strip()  # bounded: his one line of four names
    if len(said.splitlines()) != 1 or sorted(said.split()) != sorted(four):
        raise ValueError(f"{path}: {said!r} is not one line naming {' '.join(four)}")
    return True


def _killed(root: Path) -> frozenset[str]:
    """THE LADDER'S KILL VERDICTS (R-RUNGS-7): each line of the KILLED_ON file a strategy's name,
    written by lab.promotion; a line of more than one word is refused by name. No file: none."""
    path = root / KILLED_ON
    if not path.exists():
        return frozenset()
    text = path.read_text(encoding="utf-8-sig")  # bounded: one line per strategy the desk has
    names = [line.split() for line in text.splitlines()]
    if wrong := [" ".join(words) for words in names if len(words) > 1]:
        raise ValueError(f"{path}: {wrong[0]!r} is not one strategy's name")
    return frozenset(words[0] for words in names if words)


def _market(
    saved: Mapping[Line, Sequence[Bar]], out: Collection[str], venue: str
) -> dict[str, Sequence[Bar]]:
    """The index bars the buyers' market filter reads, never traded; an index line left out is
    handed empty, so every buy of the round is refused naming it (R-RUNNER-544)."""
    index = trend.INDEX[venue]
    return {ln.symbol: s for ln, s in saved.items() if ln.symbol == index} or (
        {index: ()} if index in out else {}
    )


def _round(
    desk: Desk,
    broker: placing.Paper,
    venue: str,
    now: datetime,
    only: Collection[str] = (),
    step: list[book.Sent] | None = None,
) -> None:
    """A venue's orders for today, by the money path's own day, on the bars saved before today;
    the round goes on the record with the answer to each order. A line parked by the store, or
    with no bar of the session before, is left out and named. Then each held line's stop is
    moved to 10% under its fill once (restop). A desk that dies in it runs it again. step is the
    desk step's one round list (R-RUNNER-576), handed to day.trade."""
    if set(only) == {RESTOP}:
        _stops(desk, broker, venue, now, [] if step is None else step)
        return
    today = now.date()
    kept = desk.held(today)
    whole, out, last = _fit(kept, venue, today)  #: every held line's stop is judged by `whole`
    market = _market(whole, out, venue)
    saved = {ln: s for ln, s in whole.items() if not only or ln.symbol in only}
    out = [] if only else out  #: the round again: just the lines whose orders the desk cancelled
    tell = partial(_note, desk.root, now)  #: told at his next step until delivered
    judged = list[day.Judged]()
    sent = _trade(desk, broker, saved, now, tell, step, market, judged)
    placed = list(sent) if step is None else step  #: the step's orders: the one cap
    sent = (*sent, *_four(desk, broker, saved, (now, "" if only else venue), placed))
    #: each held line's stop under its fill (R-RUNNER-220), then its thirds at 1R and 2R
    stops = bar_rounds._restop(desk, broker, venue, now, whole, last, placed, tell)
    every = (*sent, *stops)
    said, refused = _said([s for s in every if not is_zoo(s.order_id)])
    zoo = [_answer(s) for s in every if is_zoo(s.order_id)]
    if refused:  #: in full on the record, never told: the rehearsal counts the day's orders here
        full = f"{VENUES[venue]}, refused orders in full: {'; '.join(refused)}."
        _note(desk.root, now, f"{ZOO_NOTE} counts {venue} {now:%H%M} refused", full)
    bar_rounds._bar_notes(desk.root, now, venue, {True: [f"{w} ({MACHINERY})" for w in zoo]})
    words = f"{VENUES[venue]}, today's orders: {'; '.join(said) or 'none sent in this round'}."
    carried = any(s.blocker is halt.Blocker.CARRIED for s in sent)  #: still owed: not made again
    name = ORDERS.format(venue) + (" again" + ", carried" * carried) * bool(only)
    text = words + _left(desk.root, out, kept[1], last, venue)
    _record(desk.root, now, name, judged, [(s, s in kept[1]) for s in out], last)
    if out and not only and not whole:  #: every due line left out: a fault, owed at the next step
        name, text = f"{TROUBLE} no line judged {venue}", f"{name} judged no line. {text}"
    _note(desk.root, now, name, text)


def _answer(sent: book.Sent) -> str:
    """One order's answer in words: its id, the shares done and why any are not."""
    return f"{sent.order_id}, {sent.filled} shares done" + f" ({sent.reason})" * bool(sent.reason)


def _said(sent: Sequence[book.Sent]) -> tuple[list[str], list[str]]:
    """The round's orders as he is told them, and in full those told only in a group. Refusals
    that never reached the broker and differ only in their own line and numbers are one limit's:
    said once, with how many and their lines. Every other order is said by itself."""
    groups = dict[object, list[tuple[book.Sent, str, str]]]()
    for at, one in enumerate(sent):
        parts = one.order_id.split("-", 2)  #: date, strategy, line
        line, why = parts[-1], (one.reason or "").removeprefix(f"{one.order_id}: ")
        key: object = at  #: by itself
        if one.blocker not in (None, halt.Blocker.BROKER) and not one.filled and len(parts) == 3:
            limit = re.sub(rf"\b{re.escape(line)}\b|\d+(\.\d+)?", "#", why)
            key = (one.blocker, limit)
        groups.setdefault(key, []).append((one, line, why))
    said, full = list[str](), list[str]()
    for group in groups.values():
        first, line, why = group[0]
        if len(group) == 1:
            said.append(_answer(first))
            continue
        lines = ", ".join(dict.fromkeys(name for _, name, _ in group))
        if any(other != why for _, _, other in group):
            why = f"as said of {line}: {why}"
        said.append(f"{len(group)} orders refused, lines {lines}: {why}")
        full += [_answer(one) for one, _, _ in group]
    return said, full


def _left(root: Path, out: list[str], parked: Collection[str], last: date, venue: str) -> str:
    """The words on the lines left out: named, the held ones with their stop, and the market
    filter's index when it is among them."""
    held = _held_out(root, out, parked, last)
    index = trend.INDEX[venue]  #: left out, the buyers read it empty and refuse every buy
    blind = f" The market filter read no index this round: {index}, its index line, left out."
    names = [symbol for symbol in out if symbol not in held]
    left = f" Left out, parked or with no bar of {last:%a %d %b}: {', '.join(names)}."
    return left * bool(names) + "".join(held.values()) + blind * (index in out)


def _record(
    root: Path,
    now: datetime,
    name: str,
    judged: Sequence[day.Judged],
    out: Sequence[tuple[str, bool]],
    last: date,
) -> None:
    """What the round judged, kept in its own file beside the notes and never told to him: the
    lines due, the pairs decided, each line left out or dropped with its reason, and each killed
    strategy barred from a buy. Added to, never rewritten; the header only when the file is new."""
    parts = [f"{d.due} lines due, {d.pairs} strategy and line pairs decided" for d in judged]
    parts += [
        f"{s} left out: " + ("parked by the store" if parked else f"no bar of {last:%a %d %b}")
        for s, parked in out
    ]
    parts += [f"{f.symbol} dropped: {f.why}" for d in judged for f in d.dropped]
    parts += [f"{b} barred: killed by the ladder ({KILLED_ON})" for d in judged for b in d.barred]
    path = root / JUDGED_ON
    rows = [(now.isoformat(), name, "; ".join(parts or ["nothing judged"]) + ".")]
    with path.open("a", newline="", encoding="utf-8") as kept:
        csv.writer(kept).writerows([HEAD, *rows] if kept.tell() == 0 else rows)


def _stops(
    desk: Desk, broker: placing.Paper, venue: str, now: datetime, step: list[book.Sent]
) -> None:
    """The pass over the stops still owed, made again with no order of the round's but a third's
    sale, its answer on the record as a bar's is."""
    saved, _, last = _fit(desk.held(now.date()), venue, now.date())
    first, tell = len(step), partial(_note, desk.root, now)
    bar_rounds._restop(desk, broker, venue, now, saved, last, step, tell)
    thirds = [f"{s.order_id}, {s.filled} shares done" for s in step[first:] if s.asked]
    bar_rounds._bar_notes(desk.root, now, venue, {False: thirds})


def _held_out(
    root: Path, out: Sequence[str], parked: Collection[str], last: date
) -> dict[str, str]:
    """Of the lines left out, those the desk HOLDS, each with why its sell rule was not
    checked today and the level its stop rests at (R-RUNNER-312)."""
    held, levels = book.positions(root), book.levels(root)
    buys = {fill.symbol: fill.order_id for fill in book.fills(root) if fill.quantity > 0}
    why = {s: "parked by the store" if s in parked else f"no bar of {last:%a %d %b}" for s in out}
    return {
        s: f" {s} held, not judged today: {why[s]}; its stop rests at "
        f"{levels.get(f'{buys[s]}-stop', 'a level the desk has not kept')}."
        for s in out
        if held.get(s)
    }
