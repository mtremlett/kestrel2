"""t212_watch - HIS TRADING 212 ACCOUNT WATCHED (his 20 Dec 2026): every few minutes his live
holdings are read (GET only), each one's agreed stop and take-profits worked out by
desk.t212_track, and Wilder's RSI(14) and Lambert's CCI(20) read on its 5-minute, 15-minute,
1-hour, 4-hour and daily bars from the price store. He is sent one Telegram, through the desk's
one door (desk.messenger), for each thing NEW since the last look: a fill (a holding new, changed
or gone), a price at or under its stop, a take-profit reached, an RSI or CCI entering oversold or
overbought, or a guidance of desk.t212_guide (sell half on a gap up, raise the trailing stop, a stop
too tight, a holding with none). A state that holds is not told again until it has cleared. Every
message says how old its price is (his 22 Dec), and looks that keep failing are told too. Twice a
trading day he is sent the table of every holding. Plain code, no model, and no order path: what
it reads is told to him and never fed to a trading decision."""

from __future__ import annotations

import csv
import json
import os
import sqlite3
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, fields, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import bars, messenger, t212, venues
from desk.book_parts import keep
from desk.lines import POLLED_LINES, Line
from desk.spans import FIVE, SPANS, Five, Timed
from desk.store import Bar
from desk.strategy_parts import ZERO, _Wilder, rsi
from desk.t212_guide import Guide, Memory, Stops, guide
from desk.t212_track import PER_UNIT, Holding, Plan, live, plans, shown, state
from desk.t212_words import SELL_ALL, count, dated, level, lifted, reached, row, said, sells

#: The spans he named, shortest first, each with the stored span it is read from.
TIMEFRAMES = (("5m", FIVE), ("15m", "15m"), ("1h", "1h"), ("4h", "4h"), ("1d", "daily"))
RSI_PERIOD, CCI_PERIOD = 14, 20
Priced = Bar | Five | Timed  #: a bar of any span: its high, low and close are read
RSI_LOW, RSI_HIGH = Decimal(30), Decimal(70)  #: oversold under, overbought over (his 20 Dec)
CCI_LIMIT = Decimal(100)  #: CCI oversold under -100, overbought over +100
LAMBERT = Decimal("0.015")  #: Lambert's constant, so most CCI readings fall within 100
SPAN_STALE = timedelta(days=4)  #: a span whose newest bar is older is stale: a long weekend passes
BARS_BACK = (
    2000  #: bars of a span read back, enough for both indicators across weekends and holidays
)
MINUTE, MINUTES_BACK = "1m", timedelta(days=60)  #: read back for the normal dip's 20 sessions
UNREAD = (LookupError, OSError, sqlite3.Error)  #: a store that has no bars, or is locked
LOOKS_FAILED, FAILS_TOLD = "watch_failing.csv", 3  #: looks failed in a row before he is told
#: The two tables of a trading day by the UK clock (his 22 Dec: one before 08:00, one at 14:15):
#: sent at the first look from the first hour on, and not at all from the second on.
TABLE_HOURS = (("morning", time(7, 40), time(10)), ("afternoon", time(14, 15), time(16, 30)))
TABLE_ROWS = 8  #: holdings to one Telegram, which cuts a message at 4,096 characters
#: Told when neither copy of the last look's record can be read.
RECORD_LOST = (
    "T212 DATA: the watch lost its record of the last look: what stands is told again, and a"
    " holding sold since then is not told: check your fills in the app"
)
UNSENT, TRIES = "unsent.csv", 3  #: messages owed, and the refusals after which a look stops asking
ROW_MARK = (
    ""  #: the key of the first row of each record, so that one of no bytes is known as cut short
)
STOPS_UNREAD = "account stops-unread"  #: the key of his stops unread, and the day it is told
MEMORY = "guide.csv"  #: beside the last state: each holding's desk.t212_guide.Memory by ISIN
WATCH_HOME = "t212_watch"  #: under the data folder: the delivery record and the last state


def rsi_of(closes: Sequence[Decimal]) -> Decimal | None:
    """Wilder's RSI(14) at the last close, or None short of fifteen closes or on a line that has
    not moved."""
    gain, loss = _Wilder(RSI_PERIOD), _Wilder(RSI_PERIOD)
    up = down = None
    for prior, close in zip(closes, closes[1:], strict=False):
        up, down = gain.add(max(close - prior, ZERO)), loss.add(max(prior - close, ZERO))
    if up is None or down is None or up == down == ZERO:
        return None
    return rsi(up, down)


def cci_of(seen: Sequence[Priced]) -> Decimal | None:
    """Lambert's CCI(20) at the last bar: its typical price less their mean, over LAMBERT times
    their mean deviation; None short of twenty bars or on a flat line."""
    typical = [(b.high + b.low + b.close) / 3 for b in seen[-CCI_PERIOD:]]
    if len(typical) < CCI_PERIOD:
        return None
    mean = sum(typical, ZERO) / CCI_PERIOD
    spread = sum((abs(t - mean) for t in typical), ZERO) / CCI_PERIOD
    return None if spread == 0 else (typical[-1] - mean) / (LAMBERT * spread)


def zones(seen: Sequence[Priced]) -> dict[str, tuple[str, Decimal]]:
    """Each indicator past its line on these bars: name -> (oversold | overbought, its value)."""
    out = {}
    index, cci = rsi_of([b.close for b in seen]), cci_of(seen)
    if index is not None and not RSI_LOW <= index <= RSI_HIGH:
        out["RSI"] = ("oversold" if index < RSI_LOW else "overbought", index)
    if cci is not None and not -CCI_LIMIT <= cci <= CCI_LIMIT:
        out["CCI"] = ("oversold" if cci < 0 else "overbought", cci)
    return out


def store_bars(home: Path, line: Line, stored: str, now: datetime) -> Sequence[Priced]:
    """A line's bars of one stored span up to now, from the one price door."""
    path = home / bars.LIVE
    if stored == "daily":
        return bars.daily(path, line)[-BARS_BACK:]
    since = now - timedelta(seconds=SPANS[stored].seconds * BARS_BACK)
    if stored == MINUTE:
        since = now - MINUTES_BACK
    if stored == FIVE:
        return bars.five(path, line, since, now)
    return bars.timed(path, line, stored, since, now)


Reader = Callable[[Line, str], Sequence[Priced]]


@dataclass(frozen=True)
class Looked:
    """One holding's guidance at this look, the plan it stands beside, how old its price is (the
    head and the last line of a message), and whether its one-minute bars were read."""

    guide: Guide
    plan: Plan | str
    late: str
    age: str
    read: bool


def states(
    held: Sequence[Holding],
    looked: Mapping[str, Looked],
    lines: Mapping[str, Line],
    read: Reader,
    at: datetime,
) -> dict[str, str]:
    """Everything that stands now but the guidance, each by a key and the words he is told when it
    is new: every holding's fill with the one stop that counts, planned or not (one unplanned says
    why), and a planned one's TP and crossings."""
    out: dict[str, str] = {}
    for h in held:
        g, p, u = looked[h.isin].guide, looked[h.isin].plan, h.unit
        price, stop = shown(g.price, u), level(g.counts, u) if g.counts else ""
        tp = "" if isinstance(p, str) or g.memory.told else _next(p, u)
        out[f"{h.isin} held {h.shares} {h.ticker}"] = (
            f"T212 FILL: {h.ticker} held {count(h.shares)} at {shown(h.cost, u)}, now {price};"
            f" {f'its stop is {stop}' if stop else f'NOT PLANNED: {p}'}{tp}"
        )
        if isinstance(p, str):
            if not g.doubt:  #: a doubt says so itself, and what stands when it ends
                out[f"{h.isin} unchecked"] = _unchecked(h, price, p, stop)
            continue
        hit = reached(p, g.price)
        if hit > p.reached:  #: a take-profit not yet taken: told as the plan says to act on it
            lift = f" to {stop}" if hit < len(p.tps) else ""
            out[f"{h.isin} tp{hit}"] = (
                f"T212 TP{hit}: {h.ticker} {price}: {state(p, g.price)}{lift}"
            )
        out.update(crossings(p, g.price, lines[h.isin], read, at))
    return out


def _next(p: Plan, unit: str) -> str:
    """The next take-profit, none once all three are reached."""
    left = p.tps[p.reached : p.reached + 1]
    return f", TP{p.reached + 1} {shown(left[0], unit)}" if left else ""


def _unchecked(h: Holding, price: str, why: str, stop: str) -> str:
    """A plan that cannot be worked out: what still counts, and what is no longer watched."""
    if stop:
        return (
            f"T212 PLAN NOT READ: {h.ticker} {price}: {why}. Its stop is still {stop}, and still"
            " watched; no new level or take-profit is, until you are told so"
        )
    return (
        f"T212 STOP NOT CHECKED: {h.ticker} {price}: {why}. No stop of it is watched until you are"
        " told so: watch it in the app"
    )


def crossings(p: Plan, price: Decimal, line: Line, read: Reader, at: datetime) -> dict[str, str]:
    """A holding's RSI and CCI past their lines on each span he named; a span unread, short of
    bars or SPAN_STALE days old is a state of its own, told like any other, never read as calm."""
    h, out = p.holding, {}
    for name, stored in TIMEFRAMES:
        try:
            seen, why = read(line, stored), ""
        except UNREAD as err:  # reason: one span unread is told, the rest go on
            seen, why = (), str(err)
        last = seen[-1] if seen else None
        when = last.day if isinstance(last, Bar) else last.start.date() if last else None
        if not why and len(seen) < max(RSI_PERIOD + 1, CCI_PERIOD):
            why = f"{len(seen)} bars, {max(RSI_PERIOD + 1, CCI_PERIOD)} needed"
        elif not why and when is not None and at.date() - when > SPAN_STALE:
            why = f"the newest bar is of {when}"
        if why:
            out[f"{h.isin} {name} unread"] = f"T212 DATA: {h.ticker} {name} RSI/CCI not read: {why}"
            continue
        for ind, (zone, value) in zones(seen).items():
            out[f"{h.isin} {name} {ind} {zone}"] = (
                f"T212 {ind} {zone.upper()}: {h.ticker} {name} {ind} {value:.1f},"
                f" price {shown(price, h.unit)}"
            )
    return out


def new(
    was: Mapping[str, str], is_: Mapping[str, str], looked: Mapping[str, Looked]
) -> dict[str, str]:
    """What to tell: each state new since the last look, each holding no longer held, and the end of
    each that left him with something not to do or not to count on."""
    told = {k: v for k, v in is_.items() if k not in was}
    ended = [k for k in was if k not in is_]
    if any(k.startswith(STOPS_UNREAD) for k in ended) and "account" not in {
        k.split()[0] for k in is_
    }:
        told["account stops read"] = "T212 DATA: your pending stops are read again"
    for k in ended:
        isin, kind = k.split(maxsplit=1)
        one = looked.get(isin)
        if kind.startswith("held ") and one is None:
            told[k + " gone"] = f"T212 FILL: {k.split()[3]} no longer held"
        elif one and (words := _over(kind, one.guide, isin, is_)):
            told[f"{k} over"] = words
    return told


def _over(kind: str, g: Guide, isin: str, is_: Mapping[str, str]) -> str:
    """The end of a call to sell or of a time with no signals, and the stop that counts then."""
    muted = {f"{isin} doubt", f"{isin} unchecked"} & set(is_)
    stop = f"its stop is {level(g.counts, g.held.unit)}" if g.counts else "no stop is known for it"
    name = f"{g.held.ticker} {shown(g.price, g.held.unit)}"
    if kind in ("stop", "trail hit") and not muted:
        return f"T212 BACK OVER ITS STOP: {name}: the call to sell no longer stands; {stop}"
    if kind in ("doubt", "unchecked") and not muted:
        return f"T212 STOP CHECKED AGAIN: {name}: its signals are back; {stop}"
    return ""


def pending(client: t212.Client) -> tuple[dict[str, Stops] | None, str]:
    """His pending sell stops by ISIN, in the store's units: the highest level and the shares
    they cover together. None with the reason when Trading 212 will not give them, so stops
    unread are never taken for stops missing."""
    try:
        found, names = client.stops(), client.instruments()
    except t212.Refused as err:  # reason: told to him; his prices and fills go on
        return None, str(err)
    out = dict[str, Stops]()
    for s in found:
        isin, unit = names.get(s.ticker, ("", ""))
        if unit in PER_UNIT:  #: a holding in any other currency is refused by desk.t212_track.live
            was = out.get(isin, Stops())
            out[isin] = Stops(max(was.level, s.level * PER_UNIT[unit]), was.shares + s.quantity)
    return out, ""


def looks(
    held: Sequence[Holding],
    made: Sequence[Plan | str],
    now: Mapping[str, Decimal],
    lines: Mapping[str, Line],
    read: Reader,
    stops: Mapping[str, Stops] | None,
    was: Mapping[str, Memory],
    at: datetime,
) -> dict[str, Looked]:
    """Every holding's guidance by its ISIN, from its one-minute bars; one with none held still
    has its stop looked for."""
    out = {}
    for h, p in zip(held, made, strict=True):
        line, seen = lines.get(h.isin), []
        try:
            seen = [b for b in read(line, MINUTE) if isinstance(b, Timed)] if line else []
        except UNREAD as err:  # reason: told by the guide as sessions not held
            sys.stdout.write(f"{h.ticker}: one-minute bars not read: {err}\n")
        his = None if stops is None else stops.get(h.isin, Stops())
        agreed = None if isinstance(p, str) else lifted(p, now[h.isin])
        g = guide(h, now[h.isin], line, seen, his, agreed, was.get(h.isin), at)
        if g.doubt:
            p = f"{h.ticker}: {g.doubt}"
        elif not isinstance(p, str):  #: the one stop, in every word that reads the plan, and the
            hit, told = reached(p, g.price), g.memory.taken  #: take-profits not yet told alone
            p = replace(p, stop=g.counts, reached=max(p.reached, told))
            g = replace(g, memory=replace(g.memory, taken=max(told, hit)))
        if sells(g, p) in SELL_ALL:  #: sell all: no stop to set
            g = replace(g, aim=None)
        out[h.isin] = Looked(g, p, *dated(line, seen, h.unit, at), bool(seen))
    return out


def guidance(
    looked: Mapping[str, Looked], why: str, was: Mapping[str, str], at: datetime
) -> dict[str, str]:
    """Each guidance state that stands, one that could not be looked at staying as it was: so an
    unread minute is never told as a state cleared and come again."""
    out = {}
    if why:  #: a day of his begins at his morning table's hour, so that none is told in the night
        day = (venues.uk_time(at) - timedelta(hours=7, minutes=40)).date()
        out[f"{STOPS_UNREAD} {day}"] = (
            "T212 DATA: your pending stops cannot be read, so the desk cannot see one that is"
            " missing or too tight: check them in the app. It still tells you each new stop level"
            f" and each sale. ({why})"
        )
    for isin, one in looked.items():
        blind = {"tight", "unprotected"} if why else set()
        blind |= set() if one.read else {"gap", "tight", "crossed"}
        mine = {k: v for k, v in was.items() if k.split()[0] == isin and not k.endswith(" hit")}
        out.update({k: v for k, v in mine.items() if k.split()[1] in blind})
        out.update(said(one.guide))
    return out


def one_sale(is_: Mapping[str, str], looked: Mapping[str, Looked]) -> dict[str, str]:
    """The states without those that would tell him two sales of one holding at once, or to move
    the stop of one he is told to sell whole: only the sale desk.t212_guide.sells names stays."""
    out = {}
    for key, words in is_.items():
        isin, kind = key.split()[0], key.split(maxsplit=1)[1]
        one = looked.get(isin)
        sale = sells(one.guide, one.plan) if one else ""
        sold = kind in ("stop", "trail hit") or kind.startswith(("gap ", "tp"))
        moves = kind.startswith("tight ")
        whole = sale in SELL_ALL
        if one and (sold and not kind.startswith(sale or "none") or moves and whole):
            continue
        out[key] = words
    return out


def _aged(key: str, words: str, looked: Mapping[str, Looked]) -> str:
    """A state's words with how old its price is: first when LATE, and in full on the last line."""
    one = looked.get(key.split()[0])
    return words if one is None else f"{one.late}{words}\n{one.age}"


def tables(looked: Mapping[str, Looked], at: datetime) -> dict[str, str]:
    """THE TABLE OF EVERY HOLDING that is due now, by its message's name, TABLE_ROWS holdings to one
    Telegram; none on a day London is shut or outside TABLE_HOURS' hours."""
    local = venues.uk_time(at)
    today = local.date()
    due = [name for name, first, last in TABLE_HOURS if first <= local.time() < last]
    if not due or venues.sessions("LSE", today, today) != (today,):
        return {}
    rows = [row(one.guide, one.plan, one.age) for one in looked.values()]
    count = f"{len(rows)} holding{'' if len(rows) == 1 else 's'}"
    head = f"T212 TABLE {due[0]}, {local:%a %d %b %H:%M} UK, {count}"
    return {
        f"t212 table {due[0]} {today} {i // TABLE_ROWS}": "\n\n".join(
            [head, *rows[i : i + TABLE_ROWS]]
        )
        for i in range(0, max(len(rows), 1), TABLE_ROWS)
    }


def tell(
    folder: Path,
    messages: Iterable[tuple[str, str, str]],
    post: messenger.Post,
    at: datetime,
) -> tuple[int, list[str]]:
    """Each (key, name, words) through the one door: how many went, and the keys it refused."""
    sent, refused, waiting = 0, list[str](), list(messages)
    while waiting and len(refused) < TRIES:
        key, name, words = waiting.pop(0)
        try:
            messenger.send(folder, at, name, words, post)
            sent += 1
        except messenger.Undelivered as err:  # reason: kept and sent at a later look, never lost
            refused.append(key)
            sys.stdout.write(f"{key}: {err}\n")
        except UNREAD as err:  # reason: the record is locked: one wait, and all kept for later
            refused.append(key)
            sys.stdout.write(f"{key}: {err}\n")
            break
    return sent, [*(key for key, _, _ in waiting), *refused]


def send(
    folder: Path, fresh: Sequence[tuple[str, str, str]], post: messenger.Post, at: datetime
) -> tuple[int, int]:
    """What could not be sent before, each with the time it was of, then what is new: how many went,
    and how many are still owed, kept with their time so that none is lost when its state clears."""
    owed = _kept(folder / UNSENT)
    late = [
        (
            name,
            name,
            f"SENT LATE, of {venues.uk_time(datetime.fromisoformat(of)):%a %d %b %H:%M} UK, {w}",
        )
        for name, (of, w) in owed.items()
    ]
    sent, refused = tell(folder, [*late, *((name, name, w) for _, name, w in fresh)], post, at)
    owed |= {name: [at.isoformat(), w] for _, name, w in fresh}
    _keep(folder / UNSENT, {name: owed[name] for name in refused})
    return sent, len(refused)


def _copy(path: Path) -> Path:
    """Where the second copy of a record is kept, for when the first cannot be read or replaced."""
    return path.with_name(f"{path.stem}.copy.csv")


def _found(path: Path) -> list[Path]:
    """The copies held of a record, the newest first; before 22 Dec 2026 it was one JSON file."""
    both = [p for p in (path, _copy(path)) if p.is_file()]
    old = path.with_suffix(".json")
    ordered = sorted(both, key=lambda p: p.stat().st_mtime_ns, reverse=True)
    return ordered or [old] * old.is_file()


def _held(path: Path) -> dict[str, Any] | None:
    """A record of the watch's own, a key and its value a row: the newest copy that can be read,
    None when none can. One of no bytes was cut short: a record of nothing still holds its mark."""
    for one in _found(path):
        try:
            with one.open(encoding="utf-8", newline="") as rows:
                if one.suffix == ".json":
                    before: dict[str, Any] = json.load(rows)
                    return before
                found = {key: json.loads(value) for key, value in csv.reader(rows)}
            if found:
                return {key: value for key, value in found.items() if key != ROW_MARK}
            sys.stdout.write(f"{one.name} not read: it holds nothing\n")
        except (OSError, ValueError, csv.Error) as err:  # reason: said here, and the next is read
            sys.stdout.write(f"{one.name} not read: {err}\n")
    return None


def _kept(path: Path) -> dict[str, Any]:
    """The same record, empty before its first look or when no copy can be read."""
    return _held(path) or {}


def _keep(path: Path, what: Mapping[str, Any]) -> None:
    """The record written whole, twice, through the desk's one keeper: one that is open elsewhere
    leaves the other, so what was told is not told again. Neither written is raised."""
    marked = {ROW_MARK: 1, **what}
    rows, failed_ = [(key, json.dumps(value, default=str)) for key, value in marked.items()], []
    for one in (path, _copy(path)):
        try:
            keep(one, rows)
        except OSError as err:  # reason: the other copy stands; both lost is raised below
            failed_.append(err)
            sys.stdout.write(f"{one.name} not written: {err}\n")
    if len(failed_) == 2:
        raise failed_[0]


def _planned(
    held: Sequence[Holding], lines: Mapping[str, Line], daily: Callable[[Line], Sequence[Bar]]
) -> tuple[list[Plan | str], list[str]]:
    """Every holding's plan, and the lines whose daily bars could not be read."""
    unread: list[str] = []

    def asked(line: Line) -> Sequence[Bar]:
        try:
            return daily(line)
        except UNREAD as err:  #: bars never held are no failure of this look: told once, as no plan
            unread.extend([line.symbol] * (not isinstance(err, LookupError)))
            raise ValueError(f"its daily bars not read: {err}") from None

    return plans(held, lines, asked), unread


def remembered(path: Path) -> dict[str, Memory]:
    """Each holding's memory of the last look, by ISIN; one that does not parse is begun again."""
    out = {}
    for isin, m in _kept(path).items():
        try:
            out[isin] = _memory(m)
        except (KeyError, ValueError, ArithmeticError) as err:  # reason: said here, begun again
            sys.stdout.write(f"{isin}: its memory not read, begun again: {err!r}\n")
    return out


def _memory(m: Mapping[str, Any]) -> Memory:
    """A memory from its record, each field read as the class names its kind."""
    read: dict[str, Callable[[Any], Any]] = {
        "Decimal": Decimal,
        "date": date.fromisoformat,
        "date | None": lambda x: date.fromisoformat(x) if x else None,
    }
    whole = {f.name: read.get(str(f.type), lambda x: x)(m[f.name]) for f in fields(Memory)}
    steps = tuple((datetime.fromisoformat(at), Decimal(x)) for at, x in m["steps"])
    return Memory(**whole | {"steps": steps})


def _rank(key: str) -> int:
    """The order of one look's messages: what to sell, what he holds, a call that no longer stands,
    his stops, and the RSI and CCI last; the first is what goes when little can."""
    kind = key.split()[1]
    if key.endswith(" over"):
        return 2
    if kind in ("stop", "trail", "gap") or kind.startswith("tp"):
        return 0
    return 1 if kind == "held" else 4 if kind in dict(TIMEFRAMES) else 3


def _news(
    was: Mapping[str, str], is_: Mapping[str, str], looked: Mapping[str, Looked], at: datetime
) -> list[tuple[str, str, str]]:
    """What is new since the last look, each with its message's name and the age of its price. A new
    level of his stop is told once: here, or in the fill, gap, take-profit or missing stop told at
    the same look; and again when his own stop is moved and is still too low."""
    news, out = new(was, is_, looked), []
    carried = {k.split()[0] for k in news if k.split()[1][:2] in ("ga", "tp", "un")}
    bought = {k.split()[0] for k in news if k.split()[1] == "held"}
    known = {tuple(k.split()[:3]) for k in was if k.split()[1] == "level"}
    for key, words in sorted(news.items(), key=lambda told: _rank(told[0])):
        isin, kind, *more = key.split()
        told = ((isin, kind, *more[:1]) in known or isin in bought) and "own" not in more
        whole = isin in looked and sells(looked[isin].guide, looked[isin].plan) in SELL_ALL
        if kind == "level" and (isin in carried or told or whole):
            continue
        out.append((key, f"t212 {key} {at:%Y%m%d%H%M}", _aged(key, words, looked)))
    return out


def watch(
    folder: Path,
    client: t212.Client,
    lines: Mapping[str, Line],
    read: Reader,
    daily: Callable[[Line], Sequence[Bar]],
    post: messenger.Post,
    at: datetime,
) -> int:
    """ONE LOOK: read his account, work out every state, send each new one through the one door
    and keep it as the state the next look compares with. A send refused is kept with its time and
    sent at a later look. The number of holdings that
    could not be planned (each told), so the command exits 1 on any. A daily store not read, or
    a message not delivered, is raised once all else is told and kept: such a look has failed."""
    #: The stops before the holdings: one that fires in between is never told as a stop missing.
    stops, why = pending(client)
    held, now = live(client)
    made, unread = _planned(held, lines, daily)
    kept = folder / "last.csv"
    was = _held(kept)
    lost = was is None and any(p.stat().st_size for p in _found(kept))
    was = was or {}
    looked = looks(held, made, now, lines, read, stops, remembered(folder / MEMORY), at)
    is_ = one_sale(states(held, looked, lines, read, at) | guidance(looked, why, was, at), looked)
    if lost:
        is_["account record lost"] = RECORD_LOST
    sent, owed = send(folder, _news(was, is_, looked, at), post, at)
    due = ((name, name, words) for name, words in tables(looked, at).items())
    owed += len(tell(folder, due, post, at)[1])  #: asked again, made anew, while it is due
    _keep(kept, is_)
    _keep(folder / MEMORY, {isin: asdict(one.guide.memory) for isin, one in looked.items()})
    unplanned = sum(isinstance(one.plan, str) for one in looked.values())
    sys.stdout.write(
        f"{at:%Y-%m-%d %H:%M} UTC: {len(is_)} states, {sent} told, {unplanned} unplanned\n"
    )
    bad = [f"the daily bars of {', '.join(unread)} not read: their stops not checked"] * bool(
        unread
    )
    bad += [f"{owed} message{'s' * (owed > 1)} not delivered"] * bool(owed)
    if bad:
        raise ValueError("; ".join(bad))
    return unplanned


def begun(folder: Path, post: messenger.Post, at: datetime) -> None:
    """A look counts as failed until it ends well, so one killed at its time limit counts too: after
    FAILS_TOLD in a row he is told, once an hour, that no signal comes: silence is never calm."""
    was = _kept(folder / LOOKS_FAILED)
    count, since = int(was.get("count", 0)), str(was.get("since") or at.isoformat())
    why = str(was.get("why", "")) or "it did not end"
    now = {"count": count + 1, "since": since, "why": "", "back": was.get("back", False)}
    _keep(folder / LOOKS_FAILED, now)
    if count >= FAILS_TOLD:
        words = (
            f"T212 WATCH FAILED {count} looks running, so do NOT count on its signals: watch your"
            f" stops in the app. The last one: {why}"
        )
        name = f"t212 watch failed since {since}, {at:%Y%m%d%H}"  #: each run of failures its own
        tell(folder, [("watch failed", name, words)], post, at)


def ended(folder: Path, post: messenger.Post, at: datetime) -> None:
    """The look begun ended well; after an alarm he is told that signals are back, and is told
    again at the next good look when that was not delivered."""
    was, refused = _kept(folder / LOOKS_FAILED), list[str]()
    if int(was.get("count", 0)) > FAILS_TOLD or was.get("back"):
        words = "T212 WATCH BACK: your account is read again and signals reach you"
        back = ("watch back", f"t212 watch back {at:%Y%m%d%H%M}", words)
        refused = tell(folder, [back], post, at)[1]
    _keep(folder / LOOKS_FAILED, {"count": 0, "back": bool(refused)})


def failed(folder: Path, why: str) -> None:
    """Why the look begun did not end well."""
    _keep(folder / LOOKS_FAILED, {**_kept(folder / LOOKS_FAILED), "why": why})


def main(home: Path, env: Mapping[str, str]) -> int:
    """THE COMMAND, `python -m desk.t212_watch`, run every few minutes by his scheduled task."""
    now, folder, post = datetime.now(UTC), home / WATCH_HOME, messenger.telegram(env)
    lines = {ln.isin: ln for ln in POLLED_LINES if ln.isin}
    try:
        begun(folder, post, now)
    except UNREAD as err:  # reason: a count or a message locked never stops the look itself
        sys.stdout.write(f"{LOOKS_FAILED}: {err}\n")
    try:
        unplanned = watch(
            folder,
            t212.Client(t212.Side.LIVE, t212.keys(env, home / t212.KEY_FILE)),
            lines,
            lambda ln, span: store_bars(home, ln, span, now),
            lambda ln: bars.daily(home / bars.LIVE, ln),
            post,
            now,
        )
    except (t212.Refused, ValueError, *UNREAD) as err:
        failed(folder, str(err))
        raise
    ended(folder, post, now)
    return int(unplanned > 0)


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), os.environ))
